"""推荐租房子图使用的状态。"""

from typing import Any, Literal, NotRequired

from agent.state.information_collection import RecommendCollectionState
from agent.state.database_query import QueryStatus


PreferenceConfirmationStatus = Literal[
    "not_required",
    "pending",
    "confirmed",
    "corrected",
]
RecommendationStatus = Literal[
    "collecting",
    "querying",
    "complete",
    "no_match",
    "failed",
]


class RentalRecommendationState(RecommendCollectionState):
    """封装偏好补全、信息收集、SQL查询和推荐结果。"""

    user_id: NotRequired[str]
    user_preferences: NotRequired[dict[str, Any]]
    preference_load_error: NotRequired[str]

    explicit_requirement_fields: NotRequired[list[str]]
    prefilled_fields: NotRequired[list[str]]
    needs_preference_confirmation: NotRequired[bool]
    preference_confirmation_status: NotRequired[PreferenceConfirmationStatus]
    requirement_extraction_error: NotRequired[str]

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
    recommendation_status: NotRequired[RecommendationStatus]
