"""预订租房子图状态。"""

from typing import Any, Literal, NotRequired

from agent.state.database_query import QueryStatus
from agent.state.information_collection import CollectionState


BookingStatus = Literal["collecting", "validating", "success", "failed"]


class BookingState(CollectionState):
    """预订业务状态：收集字段、房源查询和订单结果。"""

    user_id: NotRequired[str | None]

    # 信息收集子图收集的预订字段
    phone: NotRequired[str | None]
    house_title: NotRequired[str | None]
    check_in_date: NotRequired[str | None]
    check_out_date: NotRequired[str | None]

    # database_query 子图共享字段（房源存在性检查）
    query_request: NotRequired[str]
    table_name: NotRequired[str]
    max_rows: NotRequired[int]
    database_schema: NotRequired[str]
    query_plan: NotRequired[dict]
    sql_query: NotRequired[str]
    checked_sql_query: NotRequired[str]
    query_attempt_count: NotRequired[int]
    max_query_attempts: NotRequired[int]
    query_status: NotRequired[QueryStatus]
    query_result: NotRequired[str]
    query_error: NotRequired[str]

    # 校验与订单结果
    booking_status: NotRequired[BookingStatus]
    booking_error: NotRequired[str]
    order_no: NotRequired[str]
    order_info: NotRequired[dict[str, Any]]
