"""历史订单子图状态。"""

from typing import Any, Literal, NotRequired

from langgraph.graph import MessagesState


OrderHistoryStatus = Literal["querying", "success", "empty", "failed"]


class OrderHistoryState(MessagesState):
    """历史订单业务状态；用户身份由主图解析后继承。"""

    user_id: NotRequired[str | None]
    order_limit: NotRequired[int]
    history_status: NotRequired[OrderHistoryStatus]
    history_error: NotRequired[str]
    orders: NotRequired[list[dict[str, Any]]]
