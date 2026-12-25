from collections.abc import Sequence
from itertools import batched
from typing import Any

from sqlalchemy import Select, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy_crud_plus import CRUDPlus

from backend.plugin.ai_buddy_group.model import AIBuddyGroup, AIBuddyGroupUser
from backend.plugin.ai_buddy_group.schema.group import CreateAIBuddyGroupParam
from backend.utils.timezone import timezone


class CRUDAIBuddyGroup(CRUDPlus[AIBuddyGroup]):
    """AI 分组数据库操作类"""

    async def get(self, db: AsyncSession, pk: int, *, for_update: bool = False) -> AIBuddyGroup | None:
        """
        获取分组

        :param db: 数据库会话
        :param pk: 分组 ID
        :param for_update: 写入分组配置前锁定分组行
        :return:
        """
        if for_update:
            stmt = await self.select(id=pk, deleted=0)
            return await db.scalar(stmt.with_for_update())
        return await self.select_model(db, pk, deleted=0)

    async def lock_groups(self, db: AsyncSession, group_ids: set[int]) -> set[int]:
        """资源侧分配与分组侧写入共用分组行锁，按主键顺序批量加锁"""
        locked = set()
        for batch in batched(sorted(group_ids), 500):
            stmt = (
                select(self.model.id)
                .where(self.model.id.in_(batch), self.model.deleted == 0)
                .order_by(self.model.id)
                .with_for_update()
            )
            locked.update(await db.scalars(stmt))
        return locked

    async def get_all_by_user_id(self, db: AsyncSession, user_id: int) -> Sequence[AIBuddyGroup]:
        """关联有效的成员记录，直接获取用户所属的有效分组"""
        stmt = (
            (await self.select(deleted=0))
            .join(AIBuddyGroupUser, AIBuddyGroupUser.group_id == self.model.id)
            .where(AIBuddyGroupUser.user_id == user_id, AIBuddyGroupUser.deleted == 0)
            .order_by(self.model.id)
        )
        return (await db.scalars(stmt)).all()

    async def get_by_name(self, db: AsyncSession, name: str) -> AIBuddyGroup | None:
        """
        通过名称获取分组

        :param db: 数据库会话
        :param name: 分组名称
        :return:
        """
        return await self.select_model_by_column(db, name=name, deleted=0)

    async def get_select(self, name: str | None) -> Select:
        """
        获取分组列表查询表达式

        :param name: 分组名称
        :return:
        """
        filters: dict[str, Any] = {'deleted': 0}
        if name is not None:
            filters['name__like'] = f'%{name}%'
        return await self.select_order('id', 'desc', **filters)

    async def get_all(self, db: AsyncSession) -> Sequence[AIBuddyGroup]:
        """
        获取所有分组

        :param db: 数据库会话
        :return:
        """
        return await self.select_models_order(db, 'id', 'desc', deleted=0)

    async def create(self, db: AsyncSession, obj: CreateAIBuddyGroupParam) -> AIBuddyGroup:
        """
        创建分组

        :param db: 数据库会话
        :param obj: 创建分组参数
        :return:
        """
        return await self.create_model(db, obj, flush=True)

    async def update(self, db: AsyncSession, pk: int, obj: dict[str, Any]) -> int:
        """
        更新分组

        :param db: 数据库会话
        :param pk: 分组 ID
        :param obj: 更新分组参数
        :return:
        """
        return await self.update_model_by_column(db, obj, id=pk, deleted=0)

    async def delete(self, db: AsyncSession, pks: list[int]) -> int:
        """
        批量删除分组

        :param db: 数据库会话
        :param pks: 分组 ID 列表
        :return:
        """
        return await self.delete_model_by_column(
            db,
            allow_multiple=True,
            logical_deletion=True,
            deleted_flag_column='deleted',
            deleted_flag_value=self.model.id,
            deleted_at_column='deleted_time',
            deleted_at_factory=timezone.now(),
            id__in=pks,
            deleted=0,
        )


ai_buddy_group_dao: CRUDAIBuddyGroup = CRUDAIBuddyGroup(AIBuddyGroup)
