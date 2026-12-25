from collections.abc import Sequence
from itertools import batched
from typing import Any

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from backend.common.exception import errors
from backend.common.pagination import paging_data
from backend.plugin.ai_buddy_group.crud.crud_group import ai_buddy_group_dao
from backend.plugin.ai_buddy_group.crud.crud_resource import (
    PUBLIC_GROUP_ID,
    RESOURCE_TYPES,
    ai_buddy_group_resource_dao,
)
from backend.plugin.ai_buddy_group.crud.crud_user import ai_buddy_group_user_dao
from backend.plugin.ai_buddy_group.enums import AIBuddyResourceScopeType, AIBuddyResourceType
from backend.plugin.ai_buddy_group.model import AIBuddyGroup
from backend.plugin.ai_buddy_group.schema.group import (
    AIBuddyGroupUserParam,
    CreateAIBuddyGroupParam,
    DeleteAIBuddyGroupParam,
    GetAIBuddyGroupDetail,
    GetAIBuddyGroupUserDetail,
    GetAIBuddyGroupWithResourceDetail,
    GetAIBuddyResourceGroupDetail,
    UpdateAIBuddyGroupParam,
    UpdateAIBuddyGroupResourceParam,
    UpdateAIBuddyResourceGroupParam,
)


class AIBuddyGroupService:
    """AI 分组服务类"""

    @staticmethod
    async def _validate_user_ids(*, db: AsyncSession, user_ids: list[int]) -> None:
        """
        校验指定用户是否存在

        :param db: 数据库会话
        :param user_ids: 用户 ID 列表
        :return:
        """
        if not user_ids:
            raise errors.RequestError(msg='用户 ID 列表不能为空')
        count = await ai_buddy_group_user_dao.count_existing_users(db, user_ids)
        if count != len(user_ids):
            raise errors.NotFoundError(msg='用户不存在')

    @staticmethod
    async def get_all(*, db: AsyncSession) -> Sequence[AIBuddyGroup]:
        """
        获取所有分组

        :param db: 数据库会话
        :return:
        """
        return await ai_buddy_group_dao.get_all(db)

    @staticmethod
    async def get(*, db: AsyncSession, pk: int) -> GetAIBuddyGroupWithResourceDetail:
        """
        获取分组详情

        :param db: 数据库会话
        :param pk: 分组 ID
        :return:
        """
        ai_buddy_group = await ai_buddy_group_dao.get(db, pk)
        if not ai_buddy_group:
            raise errors.NotFoundError(msg='分组不存在')
        resources = await ai_buddy_group_resource_dao.get_all_by_group_id(db, pk)
        resource_ids: dict[str, list[int] | None] = {f'{kind.name}_ids': [] for kind in AIBuddyResourceType}
        for resource in resources:
            field = f'{AIBuddyResourceType(resource.resource_type).name}_ids'
            scope_type = AIBuddyResourceScopeType(resource.scope_type)
            if scope_type == AIBuddyResourceScopeType.all:
                resource_ids[field] = None
            elif scope_type == AIBuddyResourceScopeType.specified:
                ids = resource_ids[field]
                if ids is not None:
                    ids.append(resource.resource_id)
        data = GetAIBuddyGroupDetail.model_validate(ai_buddy_group).model_dump()
        data.update(resource_ids)
        return GetAIBuddyGroupWithResourceDetail(**data)

    @staticmethod
    async def get_list(*, db: AsyncSession, name: str | None) -> dict[str, Any]:
        """
        获取分组列表

        :param db: 数据库会话
        :param name: 分组名称
        :return:
        """
        ai_buddy_group_select = await ai_buddy_group_dao.get_select(name)
        return await paging_data(db, ai_buddy_group_select)

    async def get_user_groups(self, *, db: AsyncSession, user_id: int) -> Sequence[AIBuddyGroup]:
        """
        获取用户所属分组

        :param db: 数据库会话
        :param user_id: 用户 ID
        :return:
        """
        await self._validate_user_ids(db=db, user_ids=[user_id])
        return await ai_buddy_group_dao.get_all_by_user_id(db, user_id)

    @staticmethod
    async def get_group_users(*, db: AsyncSession, pk: int) -> list[GetAIBuddyGroupUserDetail]:
        """
        获取分组用户

        :param db: 数据库会话
        :param pk: 分组 ID
        :return:
        """
        ai_buddy_group = await ai_buddy_group_dao.get(db, pk)
        if not ai_buddy_group:
            raise errors.NotFoundError(msg='分组不存在')
        users = await ai_buddy_group_user_dao.get_all_by_group_id(db, pk)
        return [GetAIBuddyGroupUserDetail.model_validate(user) for user in users]

    @staticmethod
    async def create(*, db: AsyncSession, obj: CreateAIBuddyGroupParam) -> None:
        """
        创建分组

        :param db: 数据库会话
        :param obj: 创建分组参数
        :return:
        """
        payload = obj.model_dump(mode='json')
        name = payload['name'].strip()
        if not name:
            raise errors.RequestError(msg='分组名称不能为空')
        description = payload['description'].strip() if payload['description'] else None
        payload.update(name=name, description=description)
        if await ai_buddy_group_dao.get_by_name(db, payload['name']):
            raise errors.ConflictError(msg='分组已存在')
        try:
            await ai_buddy_group_dao.create(db, CreateAIBuddyGroupParam(**payload))
        except IntegrityError as exc:
            raise errors.ConflictError(msg='分组已存在') from exc

    @staticmethod
    async def update(*, db: AsyncSession, pk: int, obj: UpdateAIBuddyGroupParam) -> int:
        """
        更新分组

        :param db: 数据库会话
        :param pk: 分组 ID
        :param obj: 更新分组参数
        :return:
        """
        ai_buddy_group = await ai_buddy_group_dao.get(db, pk, for_update=True)
        if not ai_buddy_group:
            raise errors.NotFoundError(msg='分组不存在')
        payload = obj.model_dump(mode='json', exclude_unset=True)
        if 'name' in payload:
            name = payload['name'].strip() if payload['name'] else ''
            if not name:
                raise errors.RequestError(msg='分组名称不能为空')
            payload['name'] = name
        if 'description' in payload:
            payload['description'] = payload['description'].strip() if payload['description'] else None
        if not payload:
            raise errors.RequestError(msg='更新内容不能为空')
        name = payload.get('name')
        if name is not None and ai_buddy_group.name != name and await ai_buddy_group_dao.get_by_name(db, name):
            raise errors.ConflictError(msg='分组已存在')
        try:
            return await ai_buddy_group_dao.update(db, pk, payload)
        except IntegrityError as exc:
            raise errors.ConflictError(msg='分组已存在') from exc

    @staticmethod
    async def update_resources(*, db: AsyncSession, pk: int, obj: UpdateAIBuddyGroupResourceParam) -> int:
        """
        更新分组资源

        :param db: 数据库会话
        :param pk: 分组 ID
        :param obj: 更新分组资源参数
        :return:
        """
        if not await ai_buddy_group_dao.get(db, pk, for_update=True):
            raise errors.NotFoundError(msg='分组不存在')
        if not obj.model_fields_set:
            raise errors.RequestError(msg='更新内容不能为空')

        resource_types: list[int] = []
        resource_payloads: list[dict[str, int]] = []
        for model, resource_type in RESOURCE_TYPES.items():
            field = f'{resource_type.name}_ids'
            if field not in obj.model_fields_set:
                continue
            ids: list[int] | None = getattr(obj, field)
            if ids:
                ids = list(dict.fromkeys(ids))
                count = await ai_buddy_group_resource_dao.count_existing_resources(db, model, ids)
                if count != len(ids):
                    raise errors.NotFoundError(msg='资源不存在或不是企业资源')
                scope_type = AIBuddyResourceScopeType.specified
            else:
                scope_type = AIBuddyResourceScopeType.all if ids is None else AIBuddyResourceScopeType.none
            resource_types.append(resource_type.value)
            resource_payloads.extend(
                {
                    'group_id': pk,
                    'resource_type': resource_type.value,
                    'scope_type': scope_type.value,
                    'resource_id': resource_id,
                }
                for resource_id in ids or [0]
            )

        await ai_buddy_group_resource_dao.delete_by_group_id_and_resource_types(db, pk, resource_types)
        return await ai_buddy_group_resource_dao.bulk_create(db, resource_payloads)

    @staticmethod
    async def get_resource_options(
        *, db: AsyncSession, resource_type: AIBuddyResourceType, name: str | None
    ) -> dict[str, Any]:
        """分页获取可分配的企业资源"""
        stmt = ai_buddy_group_resource_dao.get_option_select(resource_type, name)
        return await paging_data(db, stmt)

    @staticmethod
    async def get_resource_groups(
        *, db: AsyncSession, resource_type: AIBuddyResourceType, resource_id: int, for_update: bool = False
    ) -> GetAIBuddyResourceGroupDetail:
        """分开返回直接授权与整类授权，保留各自的管理入口"""
        if not await ai_buddy_group_resource_dao.system_resource_exists(
            db, resource_type, resource_id, for_update=for_update
        ):
            raise errors.NotFoundError(msg='资源不存在或不是企业资源')
        grants = await ai_buddy_group_resource_dao.get_resource_grants(db, resource_type, resource_id)
        detail = GetAIBuddyResourceGroupDetail(group_ids=[], all_group_ids=[], is_public=False)
        for grant in grants:
            if grant.group_id == PUBLIC_GROUP_ID:
                detail.is_public = True
            elif grant.scope_type == AIBuddyResourceScopeType.all.value:
                detail.all_group_ids.append(grant.group_id)
            else:
                detail.group_ids.append(grant.group_id)
        return detail

    async def update_resource_groups(
        self,
        *,
        db: AsyncSession,
        resource_type: AIBuddyResourceType,
        resource_id: int,
        obj: UpdateAIBuddyResourceGroupParam,
    ) -> None:
        """仅替换当前资源的直接授权，保留其他资源和整类授权"""
        current = await self.get_resource_groups(
            db=db, resource_type=resource_type, resource_id=resource_id, for_update=True
        )
        requested = set(obj.group_ids)
        existing = set(current.group_ids)
        locked = await ai_buddy_group_dao.lock_groups(db, existing | requested)
        if not requested.issubset(locked):
            raise errors.NotFoundError(msg='分组不存在')
        if locked:
            grants = await ai_buddy_group_resource_dao.get_resource_grants(db, resource_type, resource_id)
            existing = {
                g.group_id
                for g in grants
                if g.group_id in locked and g.scope_type == AIBuddyResourceScopeType.specified.value
            }
            if any(g.group_id in requested and g.scope_type == AIBuddyResourceScopeType.all.value for g in grants):
                raise errors.ConflictError(msg='分组已授权此类全部资源，请在分组侧修改整类授权')

        added = requested - existing
        removed = existing - requested
        if added:
            await ai_buddy_group_resource_dao.delete_resource_grants(db, resource_type, 0, added)
        if obj.is_public and not current.is_public:
            added.add(PUBLIC_GROUP_ID)
        if current.is_public and not obj.is_public:
            removed.add(PUBLIC_GROUP_ID)
        if removed:
            await ai_buddy_group_resource_dao.delete_resource_grants(db, resource_type, resource_id, removed)
        if added:
            await ai_buddy_group_resource_dao.bulk_create(
                db,
                [
                    {
                        'group_id': group_id,
                        'resource_type': resource_type.value,
                        'scope_type': AIBuddyResourceScopeType.specified.value,
                        'resource_id': resource_id,
                    }
                    for group_id in added
                ],
            )

    async def bind_users(self, *, db: AsyncSession, pk: int, obj: AIBuddyGroupUserParam) -> None:
        """
        绑定分组用户

        :param db: 数据库会话
        :param pk: 分组 ID
        :param obj: 用户 ID 列表
        :return:
        """
        ai_buddy_group = await ai_buddy_group_dao.get(db, pk, for_update=True)
        if not ai_buddy_group:
            raise errors.NotFoundError(msg='分组不存在')
        user_ids = list(dict.fromkeys(obj.user_ids))
        if not user_ids:
            raise errors.RequestError(msg='用户 ID 列表不能为空')
        for batch in batched(user_ids, 500):
            ids = list(batch)
            await self._validate_user_ids(db=db, user_ids=ids)
            if await ai_buddy_group_user_dao.get_all_by_group_id_and_user_ids(db, pk, ids):
                raise errors.ConflictError(msg='用户已绑定此分组')
        for batch in batched(user_ids, 500):
            await ai_buddy_group_user_dao.bulk_create(db, [{'group_id': pk, 'user_id': user_id} for user_id in batch])

    @staticmethod
    async def unbind_users(*, db: AsyncSession, pk: int, obj: AIBuddyGroupUserParam) -> int:
        """
        移除分组用户

        :param db: 数据库会话
        :param pk: 分组 ID
        :param obj: 用户 ID 列表
        :return:
        """
        ai_buddy_group = await ai_buddy_group_dao.get(db, pk, for_update=True)
        if not ai_buddy_group:
            raise errors.NotFoundError(msg='分组不存在')
        user_ids = list(dict.fromkeys(obj.user_ids))
        if not user_ids:
            raise errors.RequestError(msg='用户 ID 列表不能为空')
        count = 0
        for batch in batched(user_ids, 500):
            count += await ai_buddy_group_user_dao.delete_by_group_id_and_user_ids(db, pk, list(batch))
        return count

    @staticmethod
    async def delete(*, db: AsyncSession, obj: DeleteAIBuddyGroupParam) -> int:
        """
        批量删除分组

        :param db: 数据库会话
        :param obj: 分组 ID 列表
        :return:
        """
        count = 0
        for batch in batched(sorted(set(obj.pks)), 500):
            ids = list(batch)
            count += await ai_buddy_group_dao.delete(db, ids)
            await ai_buddy_group_user_dao.delete_by_group_ids(db, ids)
            await ai_buddy_group_resource_dao.delete_by_group_ids(db, ids)
        return count


ai_buddy_group_service: AIBuddyGroupService = AIBuddyGroupService()
