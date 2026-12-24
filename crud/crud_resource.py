from collections.abc import Sequence
from itertools import batched

from sqlalchemy import ColumnElement, and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import InstrumentedAttribute
from sqlalchemy_crud_plus import CRUDPlus

from backend.common.model import Base
from backend.plugin.ai_buddy_group.enums import AIBuddyResourceScopeType, AIBuddyResourceType
from backend.plugin.ai_buddy_group.model import AIBuddyGroup, AIBuddyGroupResource, AIBuddyGroupUser
from backend.utils.timezone import timezone


class CRUDAIBuddyGroupResource(CRUDPlus[AIBuddyGroupResource]):
    """AI 分组资源数据库操作类"""

    @staticmethod
    async def count_existing_resources(db: AsyncSession, model: type[Base], resource_ids: list[int]) -> int:
        """
        使用聚合查询统计指定模型中仍有效的资源

        :param db: 数据库会话
        :param model: 资源模型
        :param resource_ids: 资源 ID 列表
        :return:
        """
        count = 0
        for batch in batched(resource_ids, 500):
            stmt = select(func.count()).select_from(model).where(model.__table__.c.id.in_(batch), model.deleted == 0)
            count += (await db.execute(stmt)).scalar_one()
        return count

    async def get_all_by_group_id(self, db: AsyncSession, group_id: int) -> Sequence[AIBuddyGroupResource]:
        """
        获取分组资源

        :param db: 数据库会话
        :param group_id: 分组 ID
        :return:
        """
        return await self.select_models(db, group_id=group_id, deleted=0)

    async def get_all_by_group_ids(self, db: AsyncSession, group_ids: list[int]) -> Sequence[AIBuddyGroupResource]:
        """
        批量获取分组资源

        :param db: 数据库会话
        :param group_ids: 分组 ID 列表
        :return:
        """
        resources = []
        for batch in batched(group_ids, 500):
            resources.extend(await self.select_models(db, group_id__in=list(batch), deleted=0))
        return resources

    def build_visibility_criteria(
        self,
        *,
        user_id: int,
        resource_id: InstrumentedAttribute[int],
        resource_type: AIBuddyResourceType,
    ) -> ColumnElement[bool]:
        """
        使用关联子查询构建资源可见性过滤条件

        :param user_id: 用户 ID
        :param resource_id: 外层查询的资源 ID 字段
        :param resource_type: 分组资源类型
        :return:
        """
        membership = (
            select(1)
            .select_from(AIBuddyGroupUser)
            .where(
                AIBuddyGroupUser.user_id == user_id,
                AIBuddyGroupUser.deleted == 0,
                AIBuddyGroup.id == AIBuddyGroupUser.group_id,
                AIBuddyGroup.deleted == 0,
            )
        )
        visible = membership.where(
            self.model.group_id == AIBuddyGroup.id,
            self.model.deleted == 0,
            self.model.resource_type == resource_type.value,
            or_(
                self.model.scope_type == AIBuddyResourceScopeType.all.value,
                and_(
                    self.model.scope_type == AIBuddyResourceScopeType.specified.value,
                    self.model.resource_id == resource_id,
                ),
            ),
        )
        return or_(~membership.exists(), visible.exists())

    async def bulk_create(self, db: AsyncSession, objs: list[dict[str, int]]) -> int:
        """
        批量创建分组资源

        :param db: 数据库会话
        :param objs: 分组资源列表
        :return:
        """
        now = timezone.now()
        for batch in batched(objs, 500):
            await self.bulk_create_models(db, [{**obj, 'created_time': now} for obj in batch])
        return len(objs)

    async def delete_by_group_id_and_resource_types(
        self, db: AsyncSession, group_id: int, resource_types: list[int]
    ) -> int:
        """
        删除分组指定类型的资源配置

        :param db: 数据库会话
        :param group_id: 分组 ID
        :param resource_types: 资源类型列表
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
            group_id=group_id,
            resource_type__in=resource_types,
            deleted=0,
        )

    async def delete_by_group_ids(self, db: AsyncSession, group_ids: list[int]) -> int:
        """
        批量删除分组资源

        :param db: 数据库会话
        :param group_ids: 分组 ID 列表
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
            group_id__in=group_ids,
            deleted=0,
        )


ai_buddy_group_resource_dao: CRUDAIBuddyGroupResource = CRUDAIBuddyGroupResource(AIBuddyGroupResource)
