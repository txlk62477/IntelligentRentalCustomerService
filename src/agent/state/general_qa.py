"""常规问答子图使用的状态。"""

from typing import Any, Literal, NotRequired

from agent.state.context import ContextState


QARoute = Literal["direct", "search"]


class GeneralQAState(ContextState):
    """在上下文状态之上保存问答路由和联网搜索过程数据。"""

    # decide_search 节点输出的路由信息，便于在 LangSmith 中检查决策原因。
    qa_route: NotRequired[QARoute]
    need_search: NotRequired[bool]
    routing_reason: NotRequired[str]
    routing_error: NotRequired[str]
    requires_fresh_data: NotRequired[bool]

    # search_query 是可读的路由输出；query 是联网搜索子图使用的公共输入键。
    search_query: NotRequired[str]
    query: NotRequired[str]

    # 以下字段由现有联网搜索子图填充。
    search_results: NotRequired[list[dict[str, Any]]]
    browser_results: NotRequired[list[dict[str, Any]]]
    search_error: NotRequired[str]
