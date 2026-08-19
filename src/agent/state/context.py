"""独立上下文管理节点使用的状态。"""

from typing import Any, NotRequired

from langchain_core.messages import AnyMessage
from langgraph.graph import MessagesState


class ContextState(MessagesState):
    """保留完整消息，同时提供本轮经过裁剪的模型输入。"""

    user_id: NotRequired[str]
    thread_id: NotRequired[str]
    active_topic: NotRequired[str]
    context_messages: NotRequired[list[AnyMessage]]
    relevant_topic_summaries: NotRequired[list[dict[str, Any]]]
    context_stats: NotRequired[dict[str, Any]]
