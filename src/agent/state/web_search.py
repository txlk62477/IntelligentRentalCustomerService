"""联网搜索和单网页处理子图使用的状态定义。"""

from typing import Annotated, Any, NotRequired, TypedDict
import operator

from langgraph.graph import MessagesState


class WebSearchState(MessagesState):
    """保存问题、搜索结果和浏览器读取结果。"""

    # query 由搜索节点从最后一条用户消息中提取。
    query: NotRequired[str]
    # search_results 保存 AnySearch 返回的原始结构化结果。
    search_results: NotRequired[list[dict[str, Any]]]
    # browser_results 保存 Playwright 渲染网页后的增强结果。
    browser_results: NotRequired[list[dict[str, Any]]]
    # page_results 接收动态网页子图的并行输出；每次搜索开始时会显式清空。
    page_results: Annotated[list[dict[str, Any]], operator.add]
    # 外部搜索或网页读取失败时保存简化错误，供父图决定如何降级。
    search_error: NotRequired[str]


class WebPageInput(TypedDict):
    """动态分发给一个网页处理子图的输入。"""

    query: str
    page: dict[str, Any]


class WebPageState(WebPageInput, total=False):
    """单网页内部状态；截图只在网页读取和视觉分析节点之间短暂存在。"""

    page_result: dict[str, Any]


class WebPageOutput(TypedDict):
    """单网页子图返回父图的最小输出。"""

    page_results: list[dict[str, Any]]
