"""供各个 Agent 图模块共用的 LLM 构造函数。"""

import os

from langchain_deepseek import ChatDeepSeek


def build_chat_model() -> ChatDeepSeek:
    """按环境变量延迟创建 DeepSeek 对话模型。"""

    api_key = os.getenv("DEEPSEEK_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError(
            "DEEPSEEK_API_KEY is missing. Copy .env.example to .env and set it."
        )

    # 每次实际进入 LLM 节点时才创建客户端，导入图模块时不会发起网络请求。
    return ChatDeepSeek(
        api_key=api_key,
        base_url=os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com"),
        model=os.getenv("DEEPSEEK_MODEL", "deepseek-chat"),
        temperature=0,
        max_tokens=int(os.getenv("MAX_OUTPUT_TOKENS", "2048")),
    )
