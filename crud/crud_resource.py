from collections.abc import Sequence
from itertools import batched

from sqlalchemy import ColumnElement, Select, and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import InstrumentedAttribute
from sqlalchemy_crud_plus import CRUDPlus

from backend.plugin.ai_buddy.model import (
    AIBuddyExpert,
    AIBuddyKnowledgeBase,
    AIBuddyMcp,
    AIBuddyModel,
    AIBuddyProvider,
    AIBuddySkill,
)
from backend.plugin.ai_buddy.utils.ownership import SYSTEM_OWNER_USER_ID
from backend.plugin.ai_buddy_group.enums import AIBuddyResourceScopeType, AIBuddyResourceType
from backend.plugin.ai_buddy_group.model import AIBuddyGroup, AIBuddyGroupResource, AIBuddyGroupUser
from backend.utils.timezone import timezone

type ResourceModel = AIBuddyProvider | AIBuddyModel | AIBuddyMcp | AIBuddyExpert | AIBuddyKnowledgeBase | AIBuddySkill

RESOURCE_TYPES: dict[type[ResourceModel], AIBuddyResourceType] = {
    AIBuddyProvider: AIBuddyResourceType.provider,
    AIBuddyModel: AIBuddyResourceType.model,
    AIBuddyMcp: AIBuddyResourceType.mcp,
    AIBuddyExpert: AIBuddyResourceType.expert,
    AIBuddyKnowledgeBase: AIBuddyResourceType.knowledge,
    AIBuddySkill: AIBuddyResourceType.skill,
}

RESOURCE_MODELS = {kind: model for model, kind in RESOURCE_TYPES.items()}

# 公共授权只关联指定资源，不创建虚拟成员或分组
PUBLIC_GROUP_ID = 0


class CRUDAIBuddyGroupResource(CRUDPlus[AIBuddyGroupResource]):
    """AI 分组资源数据库操作类"""

    @staticmethod
    def system_resource_select(model: type[ResourceModel]) -> Select:
        """仅投影可分配的系统资源，模型通过服务商确定归属"""
        table = model.__table__.c
        stmt = select(table.id).where(table.deleted == 0)
        if model is AIBuddyModel:
            provider = AIBuddyProvider.__table__.c
            return stmt.join(AIBuddyProvider.__table__, provider.id == table.provider_id).where(
                provider.deleted == 0, provider.user_id == SYSTEM_OWNER_USER_ID
            )
        return stmt.where(table.user_id == SYSTEM_OWNER_USER_ID)

    def get_option_select(self, resource_type: AIBuddyResourceType, name: str | None) -> Select:
        """按资源类型投影授权选项，关联服务商以区分同名模型"""
        model = RESOURCE_MODELS[resource_type]
        table = model.__table__.c
        label = table.name
        if model is AIBuddyModel:
            label = func.concat(AIBuddyProvider.__table__.c.name, ' · ', table.model_id).label('name')
        public = (
            select(1)
            .select_from(self.model)
            .where(
                self.model.group_id == PUBLIC_GROUP_ID,
                self.model.resource_type == resource_type.value,
                self.model.scope_type == AIBuddyResourceScopeType.specified.value,
                self.model.resource_id == table.id,
                self.model.deleted == 0,
            )
            .exists()
        )
        stmt = self.system_resource_select(model).add_columns(label, public.label('is_public'))
        if name:
            stmt = stmt.where(label.icontains(name, autoescape=True))
        if 'sort' in table:
            stmt = stmt.order_by(table.sort.asc())
        return stmt.order_by(table.id.desc())

    async def count_existing_resources(
        self, db: AsyncSession, model: type[ResourceModel], resource_ids: list[int]
    ) -> int:
        """分批统计可分配的系统资源，避免将用户私有资源分配给分组"""
        count = 0
        stmt = self.system_resource_select(model).with_only_columns(func.count(), maintain_column_froms=True)
        for batch in batched(resource_ids, 500):
            count += await db.scalar(stmt.where(model.__table__.c.id.in_(batch)))
        return count

    async def system_resource_exists(
        self, db: AsyncSession, resource_type: AIBuddyResourceType, resource_id: int, *, for_update: bool = False
    ) -> bool:
        """检查系统资源，替换授权时锁定资源行以串行化同一资源的写入"""
        model = RESOURCE_MODELS[resource_type]
        stmt = self.system_resource_select(model).where(model.__table__.c.id == resource_id)
        if for_update:
            stmt = stmt.with_for_update(of=model.__table__)
        return await db.scalar(stmt) is not None

    async def get_resource_grants(
        self, db: AsyncSession, resource_type: AIBuddyResourceType, resource_id: int
    ) -> Sequence[AIBuddyGroupResource]:
        """关联有效分组，返回指定资源的直接授权和整类授权"""
        stmt = (
            (await self.select(resource_type=resource_type.value, deleted=0))
            .outerjoin(AIBuddyGroup, AIBuddyGroup.id == self.model.group_id)
            .where(
                or_(self.model.group_id == PUBLIC_GROUP_ID, AIBuddyGroup.deleted == 0),
                or_(
                    and_(
                        self.model.scope_type == AIBuddyResourceScopeType.all.value,
                        self.model.group_id != PUBLIC_GROUP_ID,
                    ),
                    and_(
                        self.model.scope_type == AIBuddyResourceScopeType.specified.value,
                        self.model.resource_id == resource_id,
                    ),
                ),
            )
            .order_by(self.model.group_id)
        )
        return (await db.scalars(stmt)).all()

    async def delete_resource_grants(
        self, db: AsyncSession, resource_type: AIBuddyResourceType, resource_id: int, group_ids: set[int]
    ) -> None:
        """撤销指定资源授权或清理被直接授权替代的空范围记录"""
        scope = AIBuddyResourceScopeType.specified if resource_id else AIBuddyResourceScopeType.none
        for batch in batched(group_ids, 500):
            await self.delete_model_by_column(
                db,
                allow_multiple=True,
                logical_deletion=True,
                deleted_flag_column='deleted',
                deleted_flag_value=self.model.id,
                deleted_at_column='deleted_time',
                deleted_at_factory=timezone.now(),
                group_id__in=list(batch),
                resource_type=resource_type.value,
                scope_type=scope.value,
                resource_id=resource_id,
                deleted=0,
            )

    async def get_all_by_group_id(self, db: AsyncSession, group_id: int) -> Sequence[AIBuddyGroupResource]:
        """
        获取分组资源

        :param db: 数据库会话
        :param group_id: 分组 ID
        :return:
        """
        return await self.select_models(db, group_id=group_id, deleted=0)

    def _grant_criteria(
        self, *, user_id: int, resource_id: InstrumentedAttribute[int], resource_type: AIBuddyResourceType
    ) -> ColumnElement[bool]:
        """按成员关系合并有效分组授权和企业公共授权"""
        memberships = (
            select(AIBuddyGroupUser.group_id)
            .join(AIBuddyGroup, AIBuddyGroup.id == AIBuddyGroupUser.group_id)
            .where(AIBuddyGroupUser.user_id == user_id, AIBuddyGroupUser.deleted == 0, AIBuddyGroup.deleted == 0)
        )
        specified = and_(
            self.model.scope_type == AIBuddyResourceScopeType.specified.value, self.model.resource_id == resource_id
        )
        return (
            select(1)
            .select_from(self.model)
            .where(
                self.model.resource_type == resource_type.value,
                self.model.deleted == 0,
                or_(
                    and_(self.model.group_id == PUBLIC_GROUP_ID, specified),
                    and_(
                        self.model.group_id.in_(memberships),
                        or_(self.model.scope_type == AIBuddyResourceScopeType.all.value, specified),
                    ),
                ),
            )
            .exists()
        )

    def build_visibility_criteria(self, *, user_id: int, model: type[ResourceModel]) -> ColumnElement[bool]:
        """个人资源仅归本人，系统模型还须获得所属服务商授权"""
        granted = self._grant_criteria(user_id=user_id, resource_id=model.id, resource_type=RESOURCE_TYPES[model])
        if model is AIBuddyModel:
            provider = AIBuddyProvider.__table__.alias()
            owner = (
                select(provider.c.user_id)
                .where(provider.c.id == model.provider_id, provider.c.deleted == 0)
                .scalar_subquery()
            )
            granted = and_(
                granted,
                self._grant_criteria(
                    user_id=user_id, resource_id=model.provider_id, resource_type=AIBuddyResourceType.provider
                ),
            )
        else:
            owner = model.user_id
        system = and_(owner == SYSTEM_OWNER_USER_ID, granted)
        return or_(owner == user_id, system) if user_id != SYSTEM_OWNER_USER_ID else system

    async def can_use_model(self, db: AsyncSession, user_id: int, provider_id: int, model_id: int) -> bool:
        """调用时按实际模型与服务商组合校验，在无请求上下文时同样生效"""
        table = AIBuddyModel.__table__.c
        stmt = select(table.id).where(
            table.id == model_id,
            table.provider_id == provider_id,
            table.deleted == 0,
            self.build_visibility_criteria(user_id=user_id, model=AIBuddyModel),
        )
        return await db.scalar(stmt) is not None

    async def can_use_mcps(self, db: AsyncSession, user_id: int, mcp_ids: tuple[int, ...]) -> bool:
        """仅统计本次调用的 MCP，避免加载分组全部授权"""
        table = AIBuddyMcp.__table__.c
        stmt = select(func.count(table.id)).where(
            table.deleted == 0, self.build_visibility_criteria(user_id=user_id, model=AIBuddyMcp)
        )
        for batch in batched(set(mcp_ids), 500):
            if await db.scalar(stmt.where(table.id.in_(batch))) != len(batch):
                return False
        return True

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
