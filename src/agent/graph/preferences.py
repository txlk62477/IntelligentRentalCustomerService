"""可单独调试、也可嵌入主图的用户偏好保存图编排。"""

from langgraph.graph import END, START, StateGraph
from langgraph.store.base import BaseStore

from agent.node.preferences import save_preferences
from agent.state.preferences import PreferenceState


def build_save_preferences_graph(
    *,
    store: BaseStore | None = None,
    name: str = "save_preferences",
):
    """构建只包含统一偏好保存节点的最小图。"""

    builder = StateGraph(PreferenceState)
    builder.add_node("save_preferences", save_preferences)
    builder.add_edge(START, "save_preferences")
    builder.add_edge("save_preferences", END)
    return builder.compile(name=name, store=store)


# 先注册为独立图方便在 Studio 验证，未来主图可直接把它作为子图节点复用。
save_preferences_graph = build_save_preferences_graph()
