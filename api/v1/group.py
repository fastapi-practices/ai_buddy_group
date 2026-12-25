from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query

from backend.common.pagination import DependsPagination, PageData
from backend.common.response.response_schema import ResponseModel, ResponseSchemaModel, response_base
from backend.common.security.permission import RequestPermission
from backend.common.security.rbac import DependsRBAC
from backend.database.db import CurrentSession, CurrentSessionTransaction
from backend.plugin.ai_buddy_group.enums import AIBuddyResourceType
from backend.plugin.ai_buddy_group.schema.group import (
    AIBuddyGroupQueryParam,
    AIBuddyGroupUserParam,
    CreateAIBuddyGroupParam,
    DeleteAIBuddyGroupParam,
    GetAIBuddyGroupDetail,
    GetAIBuddyGroupResourceOptionDetail,
    GetAIBuddyGroupUserDetail,
    GetAIBuddyGroupWithResourceDetail,
    GetAIBuddyResourceGroupDetail,
    UpdateAIBuddyGroupParam,
    UpdateAIBuddyGroupResourceParam,
    UpdateAIBuddyResourceGroupParam,
)
from backend.plugin.ai_buddy_group.service.group_service import ai_buddy_group_service

router = APIRouter()

ResourceTypePath = Annotated[
    AIBuddyResourceType, Path(description='资源类型（0服务商 1模型 2MCP 3专家 4知识库 5技能）')
]


@router.get(
    '/all',
    summary='获取所有 AI 分组',
    dependencies=[
        Depends(RequestPermission('ai:group:list')),
        DependsRBAC,
    ],
)
async def get_all_ai_buddy_groups(db: CurrentSession) -> ResponseSchemaModel[list[GetAIBuddyGroupDetail]]:
    data = await ai_buddy_group_service.get_all(db=db)
    return response_base.success(data=[GetAIBuddyGroupDetail.model_validate(item) for item in data])


@router.get(
    '/users/{user_id}',
    summary='获取用户所属 AI 分组',
    dependencies=[
        Depends(RequestPermission('ai:group:list')),
        DependsRBAC,
    ],
)
async def get_user_ai_buddy_groups(
    db: CurrentSession,
    user_id: Annotated[int, Path(description='用户 ID')],
) -> ResponseSchemaModel[list[GetAIBuddyGroupDetail]]:
    data = await ai_buddy_group_service.get_user_groups(db=db, user_id=user_id)
    return response_base.success(data=[GetAIBuddyGroupDetail.model_validate(item) for item in data])


@router.get(
    '/resources/{resource_type}',
    summary='分页获取可分配的企业 AI 资源',
    dependencies=[Depends(RequestPermission('ai:group:edit')), DependsRBAC, DependsPagination],
)
async def get_ai_buddy_group_resource_options_paginated(
    db: CurrentSession,
    resource_type: ResourceTypePath,
    query: Annotated[AIBuddyGroupQueryParam, Query()],
) -> ResponseSchemaModel[PageData[GetAIBuddyGroupResourceOptionDetail]]:
    page_data = await ai_buddy_group_service.get_resource_options(db=db, resource_type=resource_type, name=query.name)
    return response_base.success(data=PageData[GetAIBuddyGroupResourceOptionDetail].model_validate(page_data))


@router.get(
    '/resources/{resource_type}/{resource_id}',
    summary='获取 AI 资源的公共、直接和整类授权',
    dependencies=[Depends(RequestPermission('ai:group:list')), DependsRBAC],
)
async def get_ai_buddy_resource_groups(
    db: CurrentSession,
    resource_type: ResourceTypePath,
    resource_id: Annotated[int, Path(gt=0, description='资源 ID')],
) -> ResponseSchemaModel[GetAIBuddyResourceGroupDetail]:
    data = await ai_buddy_group_service.get_resource_groups(db=db, resource_type=resource_type, resource_id=resource_id)
    return response_base.success(data=data)


@router.put(
    '/resources/{resource_type}/{resource_id}',
    summary='替换 AI 资源的公共和直接分组授权',
    dependencies=[Depends(RequestPermission('ai:group:edit')), DependsRBAC],
)
async def update_ai_buddy_resource_groups(
    db: CurrentSessionTransaction,
    resource_type: ResourceTypePath,
    resource_id: Annotated[int, Path(gt=0, description='资源 ID')],
    obj: UpdateAIBuddyResourceGroupParam,
) -> ResponseModel:
    await ai_buddy_group_service.update_resource_groups(
        db=db, resource_type=resource_type, resource_id=resource_id, obj=obj
    )
    return response_base.success()


@router.get(
    '/{pk}',
    summary='获取 AI 分组详情',
    dependencies=[
        Depends(RequestPermission('ai:group:list')),
        DependsRBAC,
    ],
)
async def get_ai_buddy_group(
    db: CurrentSession,
    pk: Annotated[int, Path(description='分组 ID')],
) -> ResponseSchemaModel[GetAIBuddyGroupWithResourceDetail]:
    data = await ai_buddy_group_service.get(db=db, pk=pk)
    return response_base.success(data=data)


@router.get(
    '',
    summary='分页获取所有 AI 分组',
    dependencies=[
        Depends(RequestPermission('ai:group:list')),
        DependsRBAC,
        DependsPagination,
    ],
)
async def get_ai_buddy_groups_paginated(
    db: CurrentSession,
    query: Annotated[AIBuddyGroupQueryParam, Query()],
) -> ResponseSchemaModel[PageData[GetAIBuddyGroupDetail]]:
    page_data = await ai_buddy_group_service.get_list(db=db, name=query.name)
    return response_base.success(data=PageData[GetAIBuddyGroupDetail].model_validate(page_data))


@router.get(
    '/{pk}/users',
    summary='获取 AI 分组用户',
    dependencies=[
        Depends(RequestPermission('ai:group:list')),
        DependsRBAC,
    ],
)
async def get_ai_buddy_group_users(
    db: CurrentSession,
    pk: Annotated[int, Path(description='分组 ID')],
) -> ResponseSchemaModel[list[GetAIBuddyGroupUserDetail]]:
    data = await ai_buddy_group_service.get_group_users(db=db, pk=pk)
    return response_base.success(data=data)


@router.post(
    '',
    summary='创建 AI 分组',
    dependencies=[
        Depends(RequestPermission('ai:group:add')),
        DependsRBAC,
    ],
)
async def create_ai_buddy_group(db: CurrentSessionTransaction, obj: CreateAIBuddyGroupParam) -> ResponseModel:
    await ai_buddy_group_service.create(db=db, obj=obj)
    return response_base.success()


@router.post(
    '/{pk}/users',
    summary='绑定 AI 分组用户',
    dependencies=[
        Depends(RequestPermission('ai:group:edit')),
        DependsRBAC,
    ],
)
async def bind_ai_buddy_group_users(
    db: CurrentSessionTransaction,
    pk: Annotated[int, Path(description='分组 ID')],
    obj: AIBuddyGroupUserParam,
) -> ResponseModel:
    await ai_buddy_group_service.bind_users(db=db, pk=pk, obj=obj)
    return response_base.success()


@router.put(
    '/{pk}',
    summary='更新 AI 分组',
    dependencies=[
        Depends(RequestPermission('ai:group:edit')),
        DependsRBAC,
    ],
)
async def update_ai_buddy_group(
    db: CurrentSessionTransaction,
    pk: Annotated[int, Path(description='分组 ID')],
    obj: UpdateAIBuddyGroupParam,
) -> ResponseModel:
    count = await ai_buddy_group_service.update(db=db, pk=pk, obj=obj)
    if count > 0:
        return response_base.success()
    return response_base.fail()


@router.put(
    '/{pk}/resources',
    summary='更新 AI 分组资源',
    dependencies=[
        Depends(RequestPermission('ai:group:edit')),
        DependsRBAC,
    ],
)
async def update_ai_buddy_group_resources(
    db: CurrentSessionTransaction,
    pk: Annotated[int, Path(description='分组 ID')],
    obj: UpdateAIBuddyGroupResourceParam,
) -> ResponseModel:
    count = await ai_buddy_group_service.update_resources(db=db, pk=pk, obj=obj)
    if count > 0:
        return response_base.success()
    return response_base.fail()


@router.delete(
    '/{pk}/users',
    summary='移除 AI 分组用户',
    dependencies=[
        Depends(RequestPermission('ai:group:edit')),
        DependsRBAC,
    ],
)
async def unbind_ai_buddy_group_users(
    db: CurrentSessionTransaction,
    pk: Annotated[int, Path(description='分组 ID')],
    obj: AIBuddyGroupUserParam,
) -> ResponseModel:
    count = await ai_buddy_group_service.unbind_users(db=db, pk=pk, obj=obj)
    if count > 0:
        return response_base.success()
    return response_base.fail()


@router.delete(
    '',
    summary='批量删除 AI 分组',
    dependencies=[
        Depends(RequestPermission('ai:group:del')),
        DependsRBAC,
    ],
)
async def delete_ai_buddy_groups(db: CurrentSessionTransaction, obj: DeleteAIBuddyGroupParam) -> ResponseModel:
    count = await ai_buddy_group_service.delete(db=db, obj=obj)
    if count > 0:
        return response_base.success()
    return response_base.fail()
