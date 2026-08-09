# 架构总览

## 设计目标

会寻是一个模块化单体全栈应用，目标是在不牺牲数据真实性和移动端体验的前提下，组合自然语言规划、RAG 商品检索和电商业务操作。

核心约束：

1. 云 PostgreSQL + pgvector 是商品、用户与业务数据的唯一事实源。
2. Android 使用 Kotlin + Compose 原生渲染，不使用 WebView/H5 替代业务 UI。
3. HTTP 路径、请求/响应字段、状态码与 SSE v2 契约保持稳定。
4. LLM 可以分类、抽取、规划和解释，但不能编造商品事实或执行未注册工具。
5. 重要节点记录可解释 Trace 摘要，不记录原始思维链。

## 系统视图

```mermaid
flowchart TB
    subgraph Client["Android 原生客户端"]
        NAV["App Navigation"]
        FEAT["Feature UI / ViewModel"]
        DOM["Domain Contracts"]
        DATA["Data Repositories / API"]
        NAV --> FEAT --> DOM --> DATA
    end

    subgraph Server["FastAPI 模块化单体"]
        API["API Router"]
        MOD["Business Services"]
        CHAT["Thin Chat Service"]
        GRAPH["LangGraph Runner"]
        TOOLS["ToolRegistry"]
        REPO["Repositories"]
        API --> MOD
        API --> CHAT --> GRAPH
        GRAPH --> TOOLS --> MOD
        MOD --> REPO
    end

    DATA -->|"REST / SSE v2"| API
    REPO --> DB[("Cloud PostgreSQL + pgvector")]
```

## 后端分层

代码位于 `backend/app/`：

- `main.py`：暴露 FastAPI 应用实例，不承载业务逻辑。
- `api/`：聚合模块路由。
- `core/`：配置、数据库连接、应用装配、错误与运行时缓存。
- `modules/`：`catalog/search/chat/users/memory/commerce/ops` 等业务模块。
- `agent/graph/`：LangGraph 状态、节点、路由、运行器与 checkpoint 编解码。
- `agent/services/`：planning、context、recommendation、multimodal、response 等领域服务。
- `agent/tools/`：继承 `BaseTool` 的注册工具和 `ToolRegistry`。
- `agent/repositories/`：Agent Trace 等持久化边界。

业务模块内部遵循 `api → service → repository`。工具只调用 service，不直接导入 repository 或数据库模块。架构测试会检查这些边界。

商业域进一步拆分为：

- `commerce/cart/`：购物车读取和用户所有权写入。
- `commerce/addresses/`：地址区域参考数据。
- `commerce/orders/`：用户地址、订单创建和查询。

## Android 分层

Android 主代码位于 `android/app/src/main/java/com/qranger/ecommerceagent/`：

- `app/`：应用级导航。
- `core/`：`AppContainer`、网络、会话、游客历史与 design system。
- `data/`：Retrofit API、DTO、SSE 客户端和 repository 实现。
- `domain/`：领域模型与 repository 接口。
- `feature/`：按 account/auth/cart/chat/explore/product 组织 Contract、ViewModel 与 UI。

界面采用单向数据流：Compose 读取不可变 UI state，通过 Intent/Event 进入 ViewModel；ViewModel 调用 domain repository 并更新 state。`AppContainer` 仍是依赖装配入口，没有引入 Hilt。

聊天 UI 已按职责拆分为 Route、编辑器、会话历史、消息、Markdown、澄清、对比/Trace、商品卡和推荐文本解析文件。

## 数据与状态

| 状态 | 存储位置 | 隔离键 |
| --- | --- | --- |
| 商品、SKU、评价、图片向量 | 云 PostgreSQL | 业务主键 |
| 登录会话历史 | `chat_sessions/chat_messages` | 用户与会话 |
| 游客会话历史 | Android 本地 JSON | 本机身份键 |
| 长期偏好/记忆 | `user_preferences/agent_memories` | `user_id` |
| 图短期状态 | LangGraph checkpoint | `thread_id=session_id` |
| 可解释步骤 | `agent_traces` | `trace_id` |

## 兼容性边界

- API 统一挂在 `API_PREFIX`（默认 `/api`）下。
- `/api/chat/stream` 始终使用 SSE v2 信封。
- 数据库迁移只做向前增量，不由应用启动自动执行。
- `applicationId` 保持 `com.qranger.ecommerceagent`。
- 缺失商品字段返回或显示“未提供/不确定”，不能使用模型猜测补全。

进一步阅读：[Agent 与 RAG](AGENT_AND_RAG.md)、[API 参考](../reference/API.md)、[数据库参考](../reference/DATABASE.md)。
