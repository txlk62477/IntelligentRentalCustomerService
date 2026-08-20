"""可单独调试、也可嵌入主图的独立上下文管理图编排。"""

from langgraph.graph import END, START, StateGraph

from agent.node.context import build_context_nodes
from agent.state.context import ContextState


def build_context_management_graph(*, name: str = "context_management"):
    """构建只负责裁剪和召回上下文、不修改原始消息的最小图。"""

    nodes = build_context_nodes()
    builder = StateGraph(ContextState)
    builder.add_node("prepare_context", nodes.prepare_context)
    builder.add_edge(START, "prepare_context")
    builder.add_edge("prepare_context", END)
    return builder.compile(name=name)


context_management_graph = build_context_management_graph()
