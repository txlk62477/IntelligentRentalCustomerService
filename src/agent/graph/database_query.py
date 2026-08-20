"""可复用的自然语言单表只读查询子图编排。"""

from collections.abc import Callable, Collection
from typing import Any, Literal

from langgraph.graph import END, START, StateGraph

from agent.common.database import SQLTools
from agent.common.llm import build_chat_model
from agent.node.database_query import DatabaseQueryNodes
from agent.state.database_query import DatabaseQueryState


def build_database_query_graph(
    *,
    allowed_tables: Collection[str],
    model_factory: Callable[[], Any] = build_chat_model,
    sql_tools_factory: Callable[[Any], SQLTools] | None = None,
    name: str = "database_query",
):
    """构建自然语言规划、双重校验、执行和重试的查询子图。"""

    nodes = DatabaseQueryNodes(
        allowed_tables=allowed_tables,
        model_factory=model_factory,
        sql_tools_factory=sql_tools_factory,
    )
    builder = StateGraph(DatabaseQueryState)
    builder.add_node("initialize_query", nodes.initialize_query)
    builder.add_node("begin_attempt", nodes.begin_attempt)
    builder.add_node("inspect_table_schema", nodes.inspect_table_schema)
    builder.add_node("plan_query", nodes.plan_query)
    builder.add_node("compile_query", nodes.compile_query)
    builder.add_node("validate_query", nodes.validate_query)
    builder.add_node("check_query", nodes.check_query)
    builder.add_node("execute_query", nodes.execute_query)

    builder.add_edge(START, "initialize_query")
    builder.add_conditional_edges(
        "initialize_query",
        _route_after_initialization,
        {"query": "begin_attempt", "end": END},
    )
    builder.add_conditional_edges(
        "begin_attempt",
        _route_after_begin_attempt,
        {"query": "inspect_table_schema", "end": END},
    )
    _add_retryable_edge(builder, "inspect_table_schema", "plan_query")
    _add_retryable_edge(builder, "plan_query", "compile_query")
    _add_retryable_edge(builder, "compile_query", "validate_query")
    _add_retryable_edge(builder, "validate_query", "check_query")
    _add_retryable_edge(builder, "check_query", "execute_query")
    builder.add_conditional_edges(
        "execute_query",
        _route_after_execution,
        {"retry": "begin_attempt", "end": END},
    )
    return builder.compile(name=name)


def _add_retryable_edge(
    builder: StateGraph,
    source: str,
    success_target: str,
) -> None:
    builder.add_conditional_edges(
        source,
        _route_after_step,
        {
            "continue": success_target,
            "retry": "begin_attempt",
        },
    )


def _route_after_initialization(
    state: DatabaseQueryState,
) -> Literal["query", "end"]:
    return "end" if state.get("query_status") == "failed" else "query"


def _route_after_begin_attempt(
    state: DatabaseQueryState,
) -> Literal["query", "end"]:
    """只有重试入口负责判断是否已经达到最大尝试次数。"""

    return "end" if state.get("query_status") == "failed" else "query"


def _route_after_step(
    state: DatabaseQueryState,
) -> Literal["continue", "retry"]:
    if not state.get("query_error"):
        return "continue"
    return "retry"


def _route_after_execution(
    state: DatabaseQueryState,
) -> Literal["retry", "end"]:
    if state.get("query_error"):
        return "retry"
    return "end"


# Studio 独立图第一版只开放 house；其他业务通过构建函数固定自己的表白名单。
database_query_graph = build_database_query_graph(allowed_tables={"house"})
