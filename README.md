# Intelligent Rental Customer Service

一个基于 LangGraph 的多轮智能租房客服系统。项目采用“主图路由 + 独立业务子图”
架构，集成 DeepSeek、PostgreSQL、AnySearch、Playwright 和 Ollama，支持房源推荐、
预订、订单查询、订单取消、联网问答与跨会话用户偏好。

项目重点展示如何把 LLM 的语义理解能力与确定性业务规则、数据库事务、状态持久化和
故障降级结合起来。每个业务图都可在 LangGraph Studio 中单独运行和调试。

## 功能

- 多轮对话上下文整理与话题记忆召回；
- 常规问答，以及需要实时信息时的联网搜索；
- 必要信息的结构化抽取、缺失判断和 `interrupt/resume` 补充；
- 根据本轮要求和长期偏好推荐房源；
- 校验手机号、房源和日期后创建预订订单；
- 查询当前用户的历史订单；
- 按订单号、房源或入住日期筛选并确认取消订单；
- 使用受约束的查询计划生成只读 SQL；
- 使用 Playwright 读取动态网页，并以 Ollama 视觉模型补充截图证据；
- 通过输入/输出 Schema 限制各子图的公共状态接口。

## 总体架构

```mermaid
flowchart TD
    START([START]) --> LOAD[load_preferences]
    LOAD --> CONTEXT[prepare_routing_context]
    CONTEXT --> INTENT{identify_intent}
    INTENT -->|general_qa| QA[[general_qa]]
    INTENT -->|recommend_rental| RECOMMEND[[rental_recommendation]]
    INTENT -->|reserve_rental| BOOK[[rental_booking]]
    INTENT -->|order_history| HISTORY[[order_history]]
    INTENT -->|cancel_order| CANCEL[[order_cancellation]]
    QA & RECOMMEND & BOOK & HISTORY & CANCEL --> EXTRACT[extract_preference_updates]
    EXTRACT --> SAVE[save_preferences]
    SAVE --> END([END])
```

主图只负责用户身份、轻量上下文、意图路由和偏好持久化；推荐、预订、订单等业务下沉
到独立子图。父图与子图通过同名状态字段传递数据，公共输入/输出 Schema 隐藏 SQL、
重试次数和中间结果等内部字段。

`langgraph.json` 注册以下图：

| 图 | 作用 |
| --- | --- |
| `customer_service` | 智能客服主入口 |
| `general_qa` | 上下文问答与联网路由 |
| `web_search` | AnySearch、网页读取、视觉分析和答案汇总 |
| `information_collection` | 可复用的必要信息收集流程 |
| `database_query` | 受控只读 SQL 查询 |
| `rental_recommendation` | 偏好补全、信息收集和房源推荐 |
| `rental_booking` | 预订信息校验和事务下单 |
| `order_history` | 当前用户的历史订单查询 |
| `order_cancellation` | 当前用户订单筛选、确认与软取消 |

所有业务子图的真实节点和条件边 Mermaid 图见
[设计说明](<docs/智能酒店客服(1).md>)。

## 技术栈

- Python 3.12
- LangGraph / LangChain
- DeepSeek `ChatDeepSeek`
- PostgreSQL / pgvector / psycopg 3
- AnySearch
- Playwright Chromium
- Ollama Embedding 与视觉模型
- LangSmith（可选）

## 快速开始

### 1. 安装

```bash
git clone git@github.com:txlk62477/IntelligentRentalCustomerService.git
cd IntelligentRentalCustomerService

python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
playwright install chromium
```

### 2. 配置

```bash
cp .env.example .env
```

至少需要配置：

```dotenv
DEEPSEEK_API_KEY=你的DeepSeek密钥
POSTGRES_URI=postgresql://用户名:密码@localhost:5432/数据库名?sslmode=disable
CHAT_USER_ID=demo-user
CHAT_THREAD_ID=demo-thread
```

按需启用联网搜索、Ollama 和观测能力：

```dotenv
ANYSEARCH_API_KEY=你的AnySearch密钥

OLLAMA_BASE_URL=http://127.0.0.1:11434
OLLAMA_EMBEDDING_MODEL=qwen3-embedding:0.6b
OLLAMA_VISION_MODEL=qwen3-vl:4b-instruct

LANGSMITH_TRACING=false
LANGSMITH_API_KEY=
```

`.env` 已被 `.gitignore` 排除，请勿把真实 API Key、数据库密码或 SSH 私钥提交到仓库。

### 3. 准备依赖服务

- PostgreSQL 用于 LangGraph checkpoint、订单和话题记忆；checkpoint 表和
  `booking_order` 会由相应流程幂等初始化。
- 房源推荐、预订和话题记忆依赖预先准备的 `house`、
  `conversation_topic_memory` 表及 `vector` 扩展。
- Ollama 是上下文向量和网页视觉分析的可选增强能力；视觉模型不可用时联网搜索仍会
  使用 AnySearch 和 Playwright 文本。

### 4. 启动 LangGraph

```bash
source .venv/bin/activate
langgraph dev
```

默认 Agent Server 地址为 `http://127.0.0.1:2024`。启动后可在 Studio 的图选择器中
单独调试任意已注册图。

### 5. 启动示例 Web 客户端

另开一个终端：

```bash
source .venv/bin/activate
python web/app.py
```

浏览器访问 `http://127.0.0.1:8080`。Web 客户端调用 `customer_service` 主图，并处理
流式消息和 `interrupt/resume`。调试日志使用 SSE `tasks` 事件显示节点开始及真实
`result`；`updates` 仅用于状态增量和中断，因此公共输出 Schema 过滤内部字段时不会再
打印误导性的 `输出: null`。

## 测试

离线单元测试使用假模型和假数据库工具，不消耗 DeepSeek Token：

```bash
source .venv/bin/activate
python -m unittest discover -s tests/unit_tests -p "test_*.py"
```

## 稳定性与安全边界

- 所有 DeepSeek 调用统一使用 `DEEPSEEK_REQUEST_TIMEOUT` 和
  `DEEPSEEK_MAX_RETRIES`；
- Ollama Embedding、视觉预热和视觉识别分别使用 8、10、30 秒的独立超时，
  不可用时尽快进入降级路径；
- 直接问答、信息收集和联网总结失败时返回固定降级消息，不让图异常退出；
- 偏好读取或保存失败不会阻断推荐、预订和订单业务；
- 视觉模型可用就使用，不可用时自动退回文本证据；
- 入住日期必须晚于当天，退房日期必须晚于入住日期；
- 查询子图限制表白名单、单条只读语句和最大返回行数；
- 订单查询与取消始终绑定当前 `user_id`；
- 下单使用参数化 SQL 和可串行化事务，取消订单使用原子条件更新。

这些边界用于提升演示项目的可靠性，但不能替代生产环境中的鉴权、审计、限流、密钥
管理、数据库迁移和安全测试。

## 主要环境变量

| 变量 | 默认值 | 用途 |
| --- | --- | --- |
| `DEEPSEEK_MODEL` | `deepseek-chat` | 对话模型 |
| `DEEPSEEK_REQUEST_TIMEOUT` | `60` | 单次 LLM 请求超时（秒） |
| `DEEPSEEK_MAX_RETRIES` | `1` | LLM 自动重试次数 |
| `POSTGRES_URI` | — | PostgreSQL 连接地址 |
| `CHAT_USER_ID` | — | Studio/Web 调试用户 |
| `OLLAMA_BASE_URL` | `http://127.0.0.1:11434` | Ollama 服务地址 |
| `OLLAMA_EMBEDDING_MODEL` | `qwen3-embedding:0.6b` | 话题向量模型 |
| `OLLAMA_EMBEDDING_TIMEOUT` | `8` | 向量请求超时（秒） |
| `OLLAMA_VISION_MODEL` | `qwen3-vl:4b-instruct` | 网页截图识别模型 |
| `OLLAMA_VISION_WARMUP_TIMEOUT` | `10` | 视觉模型预热超时（秒） |
| `OLLAMA_VISION_TIMEOUT` | `30` | 单次视觉识别超时（秒） |
| `ANYSEARCH_API_KEY` | — | 联网搜索密钥 |
| `WEB_SCREENSHOT_RETENTION` | `none` | 截图保留策略：`none/disk/state` |

完整配置见 [.env.example](.env.example)。

## 项目结构

```text
.
├── langgraph.json                 # Agent Server 与图注册配置
├── pyproject.toml                 # Python 项目和依赖
├── src/agent/
│   ├── common/                    # LLM、数据库、搜索、视觉和记忆适配器
│   ├── graph/                     # 主图与业务子图编排
│   ├── node/                      # 节点实现
│   └── state/                     # 图状态及输入/输出 Schema
├── tests/unit_tests/              # 离线单元测试
├── web/                           # 示例聊天页面与轻量代理服务
├── docs/                          # 设计文档
└── .env.example                   # 环境变量模板
```

## 当前限制

- 仓库不包含生产房源数据，需要自行准备 `house` 表；
- 推荐结果尚未加入语义排序、通勤路线计算和实时库存服务；
- 网页视觉分析只读取页面顶部可视区域；
- 正式部署前仍需补充认证授权、数据库迁移、限流和 checkpoint 清理策略。
