"""通用只读数据库查询子图状态。"""

from typing import Literal, NotRequired, TypedDict


QueryStatus = Literal["pending", "querying", "success", "empty", "failed"]


class DatabaseQueryState(TypedDict):
    """自然语言查询请求、内部 SQL 状态和原始查询结果。"""

    query_request: str
    table_name: str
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
