from datetime import datetime

from pydantic import ConfigDict, Field, PositiveInt

from backend.common.schema import SchemaBase


class AIBuddyGroupQueryParam(SchemaBase):
    """AI 分组查询参数"""

    name: str | None = Field(None, description='分组名称')


class AIBuddyGroupSchemaBase(SchemaBase):
    """AI 分组基础模型"""

    name: str = Field(description='分组名称')
    description: str | None = Field(None, description='分组描述')


class CreateAIBuddyGroupParam(AIBuddyGroupSchemaBase):
    """创建 AI 分组参数"""


class UpdateAIBuddyGroupParam(SchemaBase):
    """更新 AI 分组参数"""

    name: str | None = Field(None, description='分组名称')
    description: str | None = Field(None, description='分组描述')


class AIBuddyGroupResourceSchemaBase(SchemaBase):
    """AI 分组资源授权范围"""

    provider_ids: list[PositiveInt] | None = Field(
        None,
        description='服务商 ID 列表，None 表示授权整类（含新增资源），空列表表示本组不授权',
    )
    model_ids: list[PositiveInt] | None = Field(
        None, description='模型 ID 列表，None 表示授权整类（含新增资源），空列表表示本组不授权'
    )
    mcp_ids: list[PositiveInt] | None = Field(
        None, description='MCP ID 列表，None 表示授权整类（含新增资源），空列表表示本组不授权'
    )
    expert_ids: list[PositiveInt] | None = Field(
        None, description='专家 ID 列表，None 表示授权整类（含新增资源），空列表表示本组不授权'
    )
    knowledge_ids: list[PositiveInt] | None = Field(
        None,
        description='知识库 ID 列表，None 表示授权整类（含新增资源），空列表表示本组不授权',
    )
    skill_ids: list[PositiveInt] | None = Field(
        None, description='技能 ID 列表，None 表示授权整类（含新增资源），空列表表示本组不授权'
    )


class UpdateAIBuddyGroupResourceParam(AIBuddyGroupResourceSchemaBase):
    """更新 AI 分组资源参数，省略的类型保持原授权"""


class GetAIBuddyGroupResourceOptionDetail(SchemaBase):
    """企业资源授权选项"""

    model_config = ConfigDict(from_attributes=True)

    id: int = Field(description='资源 ID')
    name: str = Field(description='资源名称')
    is_public: bool = Field(description='是否向企业全员开放')


class UpdateAIBuddyResourceGroupParam(SchemaBase):
    """更新资源直接授权，不改变分组的整类授权"""

    group_ids: list[PositiveInt] = Field(description='直接授权的分组 ID 列表，空列表清除直接分组授权')
    is_public: bool = Field(description='是否向企业全员开放')


class GetAIBuddyResourceGroupDetail(SchemaBase):
    """资源授权详情"""

    group_ids: list[int] = Field(description='直接授权的分组 ID 列表')
    all_group_ids: list[int] = Field(description='已授权此类全部资源的分组 ID 列表，由分组侧维护')
    is_public: bool = Field(description='是否向企业全员开放')


class AIBuddyGroupUserParam(SchemaBase):
    """AI 分组用户参数"""

    user_ids: list[int] = Field(description='用户 ID 列表')


class DeleteAIBuddyGroupParam(SchemaBase):
    """批量删除 AI 分组参数"""

    pks: list[PositiveInt] = Field(min_length=1, description='分组 ID 列表')


class GetAIBuddyGroupDetail(AIBuddyGroupSchemaBase):
    """AI 分组详情"""

    model_config = ConfigDict(from_attributes=True)

    id: int = Field(description='分组 ID')
    created_time: datetime = Field(description='创建时间')
    updated_time: datetime | None = Field(None, description='更新时间')


class GetAIBuddyGroupWithResourceDetail(GetAIBuddyGroupDetail, AIBuddyGroupResourceSchemaBase):
    """AI 分组资源详情"""


class GetAIBuddyGroupUserDetail(SchemaBase):
    """AI 分组用户详情"""

    model_config = ConfigDict(from_attributes=True)

    id: int = Field(description='分组用户 ID')
    group_id: int = Field(description='分组 ID')
    user_id: int = Field(description='用户 ID')
    created_time: datetime = Field(description='创建时间')
    updated_time: datetime | None = Field(None, description='更新时间')
