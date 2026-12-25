from collections.abc import Collection
from typing import Any

from sqlalchemy import Select
from sqlalchemy.orm import with_loader_criteria
from sqlalchemy.sql import visitors
from sqlalchemy.sql.schema import Table

from backend.plugin.ai_buddy_group.crud.crud_resource import RESOURCE_TYPES, ResourceModel, ai_buddy_group_resource_dao

AI_GROUP_RESOURCE_MODEL_CLASSES = frozenset(RESOURCE_TYPES)
AI_GROUP_RESOURCE_TABLE_MODEL_MAP = {model.__tablename__: model for model in AI_GROUP_RESOURCE_MODEL_CLASSES}


def get_statement_ai_buddy_resource_models(statement: Select[Any]) -> set[type[ResourceModel]]:
    """
    获取查询涉及的 AI 分组可控资源模型

    :param statement: SQLAlchemy 查询表达式
    :return:
    """
    resource_models: set[type[ResourceModel]] = set()
    for element in visitors.iterate(statement):
        if isinstance(element, Table):
            resource_model = AI_GROUP_RESOURCE_TABLE_MODEL_MAP.get(element.name)
            if resource_model is not None:
                resource_models.add(resource_model)
    return resource_models


def apply_ai_buddy_group_visibility_criteria(
    statement: Select[Any],
    *,
    user_id: int,
    resource_models: Collection[type[ResourceModel]],
    is_superuser: bool = False,
) -> Select[Any]:
    """
    为 AI 资源查询追加分组可见性过滤条件

    :param statement: SQLAlchemy 查询表达式
    :param user_id: 用户 ID
    :param resource_models: 查询涉及的 AI 分组可控资源模型
    :param is_superuser: 是否超级管理员
    :return:
    """
    if is_superuser:
        return statement
    options = []
    for model in resource_models:
        criteria = ai_buddy_group_resource_dao.build_visibility_criteria(user_id=user_id, model=model)
        options.append(with_loader_criteria(model, criteria, include_aliases=True))
    return statement.options(*options)
