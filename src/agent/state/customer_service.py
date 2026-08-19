"""智能客服主图使用的公共状态。"""

from typing import Any, Literal, NotRequired

from langchain_core.messages import AnyMessage

from agent.state.general_qa import GeneralQAState
from agent.common.preferences import PreferenceField
from agent.state.preferences import PreferenceUpdates


CustomerIntent = Literal[
    "general_qa",
    "recommend_rental",
    "reserve_rental",
    "order_history",
]


class CustomerServiceState(GeneralQAState):
    """主图状态；完整消息由checkpoint保存，节点只补充路由和偏好数据。"""

    # 用户身份：load_preferences 节点按 state → configurable → CHAT_USER_ID
    # 顺序解析后写入，业务子图（预订/历史订单）直接继承此字段。
    user_id: NotRequired[str | None]

    # 主图意图识别只读取最近几条消息，不执行完整的话题总结和向量召回。
    routing_messages: NotRequired[list[AnyMessage]]
    customer_intent: NotRequired[CustomerIntent]
    intent_reason: NotRequired[str]
    intent_error: NotRequired[str]

    # 跨Thread长期保存的租房偏好，以及业务子图本轮明确产生的增量。
    user_preferences: NotRequired[dict[str, Any]]
    preference_updates: NotRequired[PreferenceUpdates]
    preference_clear_fields: NotRequired[list[PreferenceField]]
    preference_extraction_error: NotRequired[str]
    preferences_saved: NotRequired[bool]
    preference_load_error: NotRequired[str]
