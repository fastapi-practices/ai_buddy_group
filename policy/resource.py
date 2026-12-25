from sqlalchemy.ext.asyncio import AsyncSession

from backend.common.exception import errors
from backend.plugin.ai_buddy.dataclasses import AIBuddyInvocationContext
from backend.plugin.ai_buddy.policy.base import AIBuddyResourcePolicy as BaseAIBuddyResourcePolicy
from backend.plugin.ai_buddy_group.crud.crud_resource import ai_buddy_group_resource_dao


class AIBuddyGroupResourcePolicy(BaseAIBuddyResourcePolicy):
    """AI 分组资源策略"""

    async def before_invoke(self, *, db: AsyncSession, context: AIBuddyInvocationContext) -> None:
        """
        AI 调用前校验分组资源范围

        :param db: 数据库会话
        :param context: AI 调用策略上下文
        :return:
        """
        if context.is_superuser:
            return
        if not await ai_buddy_group_resource_dao.can_use_model(
            db, context.user_id, context.provider_id, context.model_pk
        ):
            raise errors.AuthorizationError(msg='当前用户无权使用此模型或服务商')
        if context.mcp_ids and not await ai_buddy_group_resource_dao.can_use_mcps(db, context.user_id, context.mcp_ids):
            raise errors.AuthorizationError(msg='当前用户无权使用指定 MCP')


ai_buddy_resource_policy: AIBuddyGroupResourcePolicy = AIBuddyGroupResourcePolicy()
