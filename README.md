# 会寻 · Ecommerce Agent

[![CI](https://github.com/yuyue1413/ecommerce-agent/actions/workflows/ci.yml/badge.svg)](https://github.com/yuyue1413/ecommerce-agent/actions/workflows/ci.yml)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](backend/requirements.txt)
[![Android](https://img.shields.io/badge/Android-Kotlin%20%2B%20Compose-3DDC84?logo=android&logoColor=white)](android/)
[![FastAPI](https://img.shields.io/badge/FastAPI-PostgreSQL%20%2B%20pgvector-009688?logo=fastapi&logoColor=white)](backend/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

一个以真实商品数据为依据的 RAG 电商智能导购项目。Android 原生客户端负责对话、商品卡、澄清、对比、购物车与 Trace 展示；FastAPI 后端使用 LangGraph 编排意图规划、上下文、检索、工具调用和响应生成；云 PostgreSQL + pgvector 是唯一业务数据源。

> **English summary:** A full-stack RAG shopping agent with a native Android Compose client, FastAPI, LangGraph, PostgreSQL/pgvector, SSE v2 streaming, multimodal retrieval, cart tools, user memory, and explainable traces. Product facts are always grounded in database, retrieval evidence, or business APIs.

## 功能矩阵

| 能力 | Android | 后端 | 数据依据 |
| --- | --- | --- | --- |
| 流式导购对话 | Compose 原生消息与 Markdown | `/api/chat/stream` SSE v2 | 会话、RAG 证据 |
| 商品推荐 | 原生商品卡与加购入口 | LangGraph + 多路召回/融合/校验 | PostgreSQL 商品、SKU、评价 |
| 需求澄清 | 分组/分页选择 UI | 规则与模型联合规划 | 规范类目与用户输入 |
| 商品对比 | 原生对比表 | 注册工具与结构化响应 | 已展示商品事实 |
| 图片找同款/相似款 | 相机、图库附件 | 可选视觉理解 + 多模态检索 | 商品图片向量与商品库 |
| 购物车、地址、订单 | 原生业务页面 | 鉴权、所有权检查、业务服务 | 云 PostgreSQL |
| 长短期记忆 | 登录历史与本地游客历史 | LangGraph thread + 用户偏好/记忆 | 按 `user_id` 隔离 |
| 可解释 Trace | Trace 时间线 | `agent_traces` 摘要步骤 | 不记录原始思维链 |

## 技术栈

- Android：Kotlin、Jetpack Compose、Navigation、MVVM/MVI、单向数据流。
- Backend：Python 3.11、FastAPI、Pydantic、asyncpg、httpx。
- Agent：LangGraph、结构化规划、`BaseTool`、`ToolRegistry`。
- Retrieval：PostgreSQL、pgvector、文本/视觉向量、多通道召回、融合与重排。
- Streaming：SSE v2，统一 `{"type":"event_name","data":{}}` 信封。
- Quality：pytest、Android JUnit、Lint、Ruff、GitHub Actions。

## 架构

```mermaid
flowchart LR
    U["用户"] --> A["Android 原生客户端"]
    A -->|"REST / SSE v2"| API["FastAPI API"]
    API --> CS["Chat Service\n会话 / SSE / Trace"]
    CS --> LG["LangGraph Runner"]
    LG --> PL["Planning / Context"]
    PL --> TR["ToolRegistry"]
    TR --> SV["业务 Service"]
    SV --> RP["Repository"]
    RP --> PG[("云 PostgreSQL + pgvector")]
    LG --> RAG["RAG 召回 / 融合 / 校验"]
    RAG --> PG
    LG --> RS["Response Compose"]
    RS --> CS
    CS -->|"message / cards / clarification / ..."| A
```

后端遵循 `api → services → agent → repositories` 的依赖方向。聊天服务只负责 SSE、会话与 Trace 入口；Agent 编排位于 `backend/app/agent/graph/`；注册工具位于 `backend/app/agent/tools/`，只能通过 service 层访问业务能力。Android 采用 feature-first 展示结构，同时保留 `data/domain/core/feature` 分层。

更多设计说明见 [架构总览](docs/architecture/OVERVIEW.md) 与 [Agent/RAG 架构](docs/architecture/AGENT_AND_RAG.md)。

## 项目结构

```text
.
├── .github/workflows/          # 后端与 Android CI
├── android/                    # Kotlin + Compose 原生客户端
│   └── app/src/
│       ├── main/java/.../
│       │   ├── app/            # 导航与应用级入口
│       │   ├── core/           # DI、网络、会话、设计系统
│       │   ├── data/           # API DTO 与 repository 实现
│       │   ├── domain/         # 领域模型与 repository 契约
│       │   └── feature/        # account/auth/cart/chat/explore/product
│       └── test/               # Android 单元测试
├── backend/
│   ├── app/
│   │   ├── api/                # 路由聚合
│   │   ├── core/               # 配置、数据库、应用生命周期
│   │   ├── modules/            # 目录、搜索、聊天、用户、商业域
│   │   └── agent/              # LangGraph、服务、工具与 Trace
│   ├── tests/                  # unit / contract / architecture
│   ├── scripts/                # 运维与诊断脚本
│   └── requirements*.txt
├── database/migrations/        # 云 PostgreSQL 增量迁移
├── docs/
│   ├── architecture/           # 架构说明
│   ├── guides/                 # 开发、测试、部署、排障
│   └── reference/              # API、数据库、配置参考
├── scripts/                    # 仓库发布前检查
├── CONTRIBUTING.md
├── SECURITY.md
└── LICENSE
```

## 快速开始

### 1. 前置条件

- Python 3.11。
- 可用的云 PostgreSQL，并已安装 pgvector 扩展。
- Android Studio / Android SDK，JDK 21 用于 CI 与 Gradle，Android 模块目标 JVM 为 17。
- 需要完整 Agent 能力时，准备 LLM 与 Embedding 服务凭据。

项目不会引入本地数据库作为云 PostgreSQL 的替代品。

### 2. 启动后端

```bash
cd backend
python -m venv .venv
# Linux / macOS
source .venv/bin/activate
# Windows PowerShell: .\.venv\Scripts\Activate.ps1

python -m pip install -r requirements.txt
cp .env.example .env
python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

请只在本地 `backend/.env` 填写真实配置；该文件已忽略，禁止提交。启动后可访问：

- 健康检查：`http://127.0.0.1:8000/api/health`
- OpenAPI：`http://127.0.0.1:8000/openapi.json`
- Swagger UI：`http://127.0.0.1:8000/docs`

### 3. 执行数据库迁移

迁移文件位于 `database/migrations/`，按编号从小到大在目标云数据库执行。当前仓库从 `006_user_memory.sql` 延续至 `014_product_chunk_retrieval_facets.sql`；迁移不会由应用启动过程自动写入。

```bash
psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f database/migrations/006_user_memory.sql
# 按顺序继续执行后续迁移
```

执行前先备份并确认环境。数据库对象说明见 [数据库参考](docs/reference/DATABASE.md)。

### 4. 运行 Android

在 `android/local.properties` 配置本机 SDK 和后端地址：

```properties
sdk.dir=C\:\\Android\\Sdk
apiBaseUrl=http://127.0.0.1:8000/
# 仅当附件需要独立公网前缀时填写
attachmentPublicBaseUrl=
```

`local.properties` 只属于本机，不应提交。模拟器安装调试包时，`installDebug` 会尝试执行 `adb reverse`；普通编译不会依赖 ADB。

```bash
cd android
./gradlew assembleDebug
./gradlew installDebug
```

## 配置

`backend/.env.example` 是完整模板，关键配置组如下：

| 配置组 | 示例键 | 说明 |
| --- | --- | --- |
| 应用 | `APP_ENV`, `API_PREFIX` | 运行环境与 API 前缀 |
| PostgreSQL | `POSTGRES_*` | 云数据库连接与连接池 |
| Embedding | `EMBEDDING_*` | 向量服务、模型、维度与批量大小 |
| LLM | `LLM_*` | 规划和响应模型 |
| 视觉理解 | `ENABLE_IMAGE_UNDERSTANDING`, `VISION_LLM_*` | 默认关闭的图片语义补充 |
| LangGraph | `LANGGRAPH_CHECKPOINT_*` | checkpoint 后端和开关 |
| Agent 超时 | `AGENT_*_TIMEOUT_SECONDS` | 各阶段预算与降级阈值 |
| 附件 | `CHAT_ATTACHMENT_*` | 本地运行时附件目录与大小上限 |
| Trace | `ENABLE_DEBUG_TRACE_API` | 调试 Trace 查询开关 |

完整解释见 [配置参考](docs/reference/CONFIGURATION.md)。不要在公开 Issue、日志或截图中暴露 `.env`、令牌、数据库地址或用户数据。

## SSE v2 契约

`POST /api/chat/stream` 返回 Server-Sent Events。每个事件的 `event:` 名称必须等于 JSON 中的 `type`：

```text
event: message
data: {"type":"message","data":{"content":"为你找到…","mode":"delta"}}
```

允许的事件：

```text
start / status / message / cards / clarification / compare_table /
cart_update / trace_ref / done / error
```

- 流式文本使用 `message`，并设置 `data.mode="delta"`。
- 商品卡只使用 `cards`，不再兼容旧的 `product_cards`。
- 澄清事件可同时返回 `options` 与 `groups`，供 Android 原生选择 UI 使用。
- `done` 是正常结束标志；失败使用结构化 `error`。

请求、响应与鉴权细节见 [API 参考](docs/reference/API.md)。

## 测试

后端：

```bash
cd backend
python -m compileall -q app tests scripts
python -m pytest -q
ruff check app tests scripts
ruff format --check app tests scripts
```

Android：

```bash
cd android
./gradlew compileDebugKotlin
./gradlew testDebugUnitTest
./gradlew lintDebug
./gradlew assembleDebug
```

仓库发布检查：

```bash
python scripts/verify_repository.py
```

测试分层、网络依赖和常见命令见 [测试指南](docs/guides/TESTING.md)。

## 安全与数据边界

- 商品 ID、名称、价格、图片、库存和属性只能来自 PostgreSQL、RAG 证据或业务 API。
- 缺失事实展示为“未提供”或“不确定”，不得由模型猜测。
- 工具输入必须通过 Pydantic 校验；购物车写入必须检查登录用户所有权。
- 登录用户历史存储在云端；游客历史仅保存在 Android 本地 JSON。
- Trace 只保存可解释摘要，不记录原始 chain-of-thought。
- `backend/var/`、`local-artifacts/`、环境文件、构建产物和数据库转储均不得进入 Git。

安全问题请按 [SECURITY.md](SECURITY.md) 的私下报告流程处理。

## 常见问题

| 现象 | 优先检查 |
| --- | --- |
| 后端启动时报数据库连接失败 | `POSTGRES_*`、网络白名单、SSL/端口、迁移状态 |
| Android 无法连接本机 API | `apiBaseUrl`、后端监听地址、模拟器 `adb reverse tcp:8000 tcp:8000` |
| Gradle 下载连接到错误代理 | 用户级 `gradle.properties` 中的 `systemProp.*proxy*`，不要把本机代理写入仓库 |
| 对话只返回降级结果 | LLM/Embedding 可用性、阶段超时、Trace 摘要 |
| 图片搜索没有生效 | 附件上传、`ENABLE_IMAGE_UNDERSTANDING`、图片向量覆盖率 |
| 商品事实缺失 | 数据库商品/SKU/评价数据；前端应显示“未提供”而不是补猜 |

更完整的诊断顺序见 [排障指南](docs/guides/TROUBLESHOOTING.md)。

## 文档

- [文档索引](docs/README.md)
- [架构总览](docs/architecture/OVERVIEW.md)
- [Agent 与 RAG](docs/architecture/AGENT_AND_RAG.md)
- [开发指南](docs/guides/DEVELOPMENT.md)
- [测试指南](docs/guides/TESTING.md)
- [部署指南](docs/guides/DEPLOYMENT.md)
- [排障指南](docs/guides/TROUBLESHOOTING.md)
- [API 参考](docs/reference/API.md)
- [数据库参考](docs/reference/DATABASE.md)
- [配置参考](docs/reference/CONFIGURATION.md)

## 贡献

提交变更前请阅读 [CONTRIBUTING.md](CONTRIBUTING.md)。核心要求是保持 REST/SSE/数据库兼容，遵守后端依赖方向与 Android 原生 UI 约束，并让相关测试、文档和发布检查通过。

## 许可

本项目使用 [MIT License](LICENSE)，版权归 `2026 yuyue1413`。
