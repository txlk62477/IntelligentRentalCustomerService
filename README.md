# 智能客服系统（LangGraph 基础工程）

这是一个按 LangGraph 官方应用结构创建的 Python 项目。目前包含：

- DeepSeek 官方接口可由 `langchain-deepseek` 的 `ChatDeepSeek` 调用；
- LangGraph Agent Server 和 Studio 可以加载并运行图；
- 启用 LangSmith 后可以自动查看调用链；
- 项目可以构建为官方 LangGraph Docker 镜像。
- 可复用的“必要信息收集”子图。
- 可复用的上下文感知常规问答子图。
- 可复用的 AnySearch + Playwright + 本地Qwen视觉识别联网搜索子图。
- PostgreSQL 用户偏好统一保存节点。

联网搜索和偏好保存目前可以在 Studio 中单独调试，未来由租房客服主图按需调用。

## 1. 配置环境变量

项目已生成本地 `.env`，请至少填写：

```dotenv
DEEPSEEK_API_KEY=你的DeepSeek密钥
LANGSMITH_TRACING=true
LANGSMITH_API_KEY=你的LangSmith密钥
```

如果暂时不需要 LangSmith 云端追踪，保持 `LANGSMITH_TRACING=false` 即可。不要提交 `.env`。

## 2. 启动官方开发服务

```bash
source .venv/bin/activate
langgraph dev
```

默认服务地址为 `http://127.0.0.1:2024`。命令启动后会输出 Studio 地址。

- `information_collection`：租房推荐信息收集图；
- `context_management`：最近消息窗口、话题总结和向量召回图；
- `general_qa`：上下文处理、联网判断、直接回答或联网回答的常规问答图；
- `web_search`：正式的联网搜索子图；
- `save_preferences`：统一保存用户跨会话偏好的最小图；
- `anysearch_test`：AnySearch 搜索、Playwright读取动态网页后，由DeepSeek生成答案的调试图。

信息收集图只有在城市、最低预算和最高预算都收集完成时才返回
`collection_status=complete`。区域和房型是可选字段，不阻塞完成；连续 3 次
LLM 抽取仍缺少必要字段时返回 `collection_status=incomplete`，并在
`missing_required_fields` 中说明缺少哪些字段。

上下文管理图不会删除或覆盖原始 `messages`。它保留最近10条 Human/AI 消息，
把更早且未处理的消息交给DeepSeek按动态话题总结，再使用Windows Ollama的
`qwen3-embedding:0.6b`生成1024维向量并写入PostgreSQL pgvector。

每轮根据当前消息及前两条消息生成查询向量，先召回5个候选摘要，再由DeepSeek
筛选最多3个，最终输出到 `context_messages`。后续LLM节点应使用
`context_messages`，而不是直接使用完整 `messages`。关键输出字段包括：

```text
active_topic
context_messages
relevant_topic_summaries
context_stats
```

正式联网搜索图会把AnySearch返回的每个网页动态分发到独立的
`process_webpage`子图。每个子图先使用Playwright读取完整文本、JSON响应并截取
顶部1440×1000可视区域，然后立即调用Windows Ollama中的
`qwen3-vl:4b-instruct`提取与问题相关的动态时间、价格、状态、图表等视觉证据。
不同网页流水线并行执行，默认最多同时运行3个浏览器、2个视觉请求。

```dotenv
OLLAMA_VISION_MODEL=qwen3-vl:4b-instruct
OLLAMA_VISION_TIMEOUT=120
WEB_BROWSER_MAX_CONCURRENCY=3
WEB_VISION_MAX_CONCURRENCY=2
WEB_SCREENSHOT_RETENTION=none
WEB_SCREENSHOT_DIR=artifacts/web_screenshots
```

`WEB_SCREENSHOT_RETENTION`支持 `none`、`disk` 和 `state`。默认 `none`只保留
`vision_description`；`disk`保存JPEG并在状态中记录路径；`state`把Base64保留在
状态中。单个截图或视觉请求失败时会降级使用网页文本，不中断其他网页。

Windows Ollama需要允许WSL访问，当前开发配置为：

```dotenv
OLLAMA_BASE_URL=http://host.docker.internal:11434
OLLAMA_EMBEDDING_MODEL=qwen3-embedding:0.6b
CONTEXT_RECENT_MESSAGES=10
CONTEXT_RETRIEVAL_TOP_K=5
CONTEXT_SELECTED_TOP_K=3
CONTEXT_TOPIC_MERGE_THRESHOLD=0.70
```

Ollama不可用时会退化为最近5个数据库摘要；DeepSeek筛选也不可用时只使用最近
10条消息，不阻塞主业务。话题记忆按 `user_id + thread_id` 隔离。

测试 AnySearch 搜索图前，还需要在 `.env` 中填写：

```dotenv
ANYSEARCH_API_KEY=你的AnySearch密钥
```

在 Studio 中选择 `web_search`（或保留的 `anysearch_test`），输入消息即可在
LangSmith Trace 中查看：

```text
anysearch_search → playwright_read → generate_answer
```

AnySearch返回多少条结果，Playwright就读取多少条，默认最多同时打开3个页面。
如果单个网页超时、拒绝访问或读取失败，该条结果会保留AnySearch原始内容，
不会导致整次问答失败。第一版提取JavaScript渲染后的DOM文本和JSON响应，
暂不使用截图或视觉模型。

## 3. 运行离线测试

测试使用假的结构化模型，不会消耗 DeepSeek Token：

```bash
source .venv/bin/activate
python -m unittest discover -s tests -t . -v
```

首次安装依赖后，还需要下载Playwright使用的Chromium浏览器：

```bash
playwright install chromium
```

## 4. PostgreSQL

当前 WSL 开发环境连接地址为：

```text
postgresql://langchain:langchain_dev@localhost:5432/langchain?sslmode=disable
```

`借鉴/sql/bitehouse_prd.sql` 是 MySQL 导出文件。项目保留原文件不动，并通过
PostgreSQL 导入器将其中 8,912 条房源写入 `public.house`：

```bash
cd /home/lk/langchain/intelligent_customer_service
source .venv/bin/activate
python ../借鉴/sql/import_bitehouse_to_postgres.py
```

导入器使用房源 `id` 执行 upsert，可安全重复运行，不会先删除现有表。
PostgreSQL 表结构位于 `借鉴/sql/postgresql_schema.sql`。

`save_preferences` 只保存业务子图明确写入 `preference_updates` 的字段，不调用
LLM 猜测。当前支持城市、区域列表、预算范围、房型列表、整租/合租、通勤地点和
最长通勤时间。Studio 最小输入示例：

```json
{
  "preference_updates": {
    "city": "北京",
    "districts": ["朝阳区", "海淀区"],
    "budget_min": 3000,
    "budget_max": 6000,
    "room_types": ["一室一厅"],
    "rental_mode": "整租",
    "commute_location": "国贸",
    "max_commute_minutes": 45
  }
}
```

Studio 调试默认使用 `.env` 的 `CHAT_USER_ID`。正式调用时应在 State 或
`configurable.user_id` 中提供真实用户编号。

历史话题摘要存储在 `public.conversation_topic_memory`，包括话题、摘要、重要事实、
原始消息标识和 `vector(1024)`。表结构和HNSW余弦索引也位于
`借鉴/sql/postgresql_schema.sql`。

## 5. Docker

使用 LangGraph CLI 按官方方式构建 Agent Server 镜像：

```bash
source .venv/bin/activate
langgraph build --api-version 0.12.4 -t intelligent-customer-service:dev
```

`langgraph.json` 使用Debian基础镜像，并在构建阶段安装Playwright Chromium及其
系统依赖；Wolfi镜像不适合当前浏览器运行需求。

生产形态的 Agent Server 还需要 PostgreSQL、Redis，以及相应的 LangSmith/LangGraph 授权配置。日常开发优先使用 `langgraph dev`。

## 项目结构

```text
.
├── langgraph.json
├── pyproject.toml
├── src/agent/
│   ├── common/                 # 公共配置、模型工厂、视觉客户端和 PostgreSQL 仓储
│   ├── node/                   # 上下文、信息收集、联网搜索和偏好保存节点
│   ├── state/                  # 公共状态与业务状态
│   ├── context_management.py      # 独立上下文管理图编排
│   ├── general_qa.py               # 常规问答子图编排
│   ├── information_collection.py  # 信息收集子图编排
│   ├── web_search.py              # 联网搜索子图编排
│   └── preferences.py             # 偏好保存图编排
├── src/test/
│   └── search_graph.py            # LangSmith 搜索问答调试图
├── tests/unit_tests/
├── .env.example
└── ../借鉴/sql/                    # 数据库表结构、原始数据和导入器
```
