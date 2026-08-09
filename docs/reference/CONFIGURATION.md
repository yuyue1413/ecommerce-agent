# 配置参考

## 加载规则

后端模板为 `backend/.env.example`，本地真实配置为被忽略的 `backend/.env`。新增变量必须同时更新模板、README 和本文件。模板只能使用空值或明显占位值。

## 应用与数据库

| 变量 | 说明 |
| --- | --- |
| `APP_NAME`, `APP_ENV`, `LOG_LEVEL` | 应用标识、环境与日志级别 |
| `API_PREFIX` | API 前缀，默认 `/api` |
| `POSTGRES_HOST/PORT/DB/USER/PASSWORD` | 云 PostgreSQL 连接 |
| `POSTGRES_MIN_POOL_SIZE`, `POSTGRES_MAX_POOL_SIZE` | 连接池范围 |
| `POSTGRES_CONNECT_TIMEOUT_SECONDS` | 首次连接超时 |
| `POSTGRES_RECONNECT_BACKOFF_SECONDS` | 重连退避 |

## Embedding 与 RAG

| 变量 | 说明 |
| --- | --- |
| `EMBEDDING_PROVIDER/BASE_URL/API_KEY/MODEL` | 向量服务 |
| `EMBEDDING_DIMENSIONS` | 必须与数据库向量列一致 |
| `EMBEDDING_VECTOR_TYPE` | 默认 `halfvec` |
| `EMBEDDING_INPUT_TYPE` | 默认多模态 |
| `EMBEDDING_BATCH_SIZE` | 批处理大小 |
| `RAG_TOP_K_DEFAULT`, `RAG_TOP_K_MAX` | 默认与最大返回量 |
| `RAG_RATING_SUMMARY_TIMEOUT_SECONDS` | 评分摘要预算 |
| `RAG_PARALLEL_RECALL_ENABLED` | 并行召回开关 |
| `RAG_STAGE_TIMEOUT_SECONDS` | 单阶段检索预算 |

## LLM 与视觉

| 变量 | 说明 |
| --- | --- |
| `LLM_PROVIDER/BASE_URL/API_KEY/MODEL` | 规划与响应模型 |
| `LLM_TEMPERATURE`, `LLM_TIMEOUT_SECONDS` | 采样与请求预算 |
| `ENABLE_IMAGE_UNDERSTANDING` | 图片理解总开关，默认 false |
| `VISION_LLM_BASE_URL/API_KEY/MODEL` | 视觉模型 |
| `VISION_LLM_TIMEOUT_SECONDS` | 视觉请求预算 |

视觉模型只产生检索线索，不是商品事实源。

## Agent 与 LangGraph

| 变量 | 说明 |
| --- | --- |
| `LANGGRAPH_CHECKPOINT_ENABLED` | checkpoint 开关 |
| `LANGGRAPH_CHECKPOINT_BACKEND` | `memory` 或配置支持的 PostgreSQL 后端 |
| `AGENT_UNIFIED_PLANNING_TIMEOUT_SECONDS` | 统一规划预算 |
| `AGENT_HYBRID_RULE_DIRECT_THRESHOLD` | 规则直接路由阈值 |
| `AGENT_HYBRID_RULE_ASSIST_THRESHOLD` | 规则辅助阈值 |
| `AGENT_HYBRID_LLM_*_TIMEOUT_SECONDS` | 混合路由模型预算 |
| `AGENT_CATALOG_PRECHECK_TIMEOUT_SECONDS` | 目录预检预算 |
| `AGENT_MEMORY_LOAD_TIMEOUT_SECONDS` | 记忆加载预算 |
| `AGENT_CONTEXT_TOOL_TIMEOUT_SECONDS` | 上下文工具预算 |
| `AGENT_FEATURE_FILTER_TIMEOUT_SECONDS` | 特征过滤预算 |
| `AGENT_COMPOSE_FIRST_DELTA_TIMEOUT_SECONDS` | 首个文本 delta 预算 |
| `AGENT_EXIT_POST_DONE_TIMEOUT_SECONDS` | 完成后的收尾预算 |

PostgreSQL checkpoint 需要先执行对应迁移；无论 checkpoint 后端如何，业务数据仍来自云 PostgreSQL。

## 认证、附件与外部上下文

| 变量 | 说明 |
| --- | --- |
| `JWT_SECRET_KEY`, `JWT_ALGORITHM` | JWT 签名配置 |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | 令牌有效期 |
| `DEV_DEFAULT_ACCOUNT/PASSWORD` | 仅开发环境默认账户 |
| `CHAT_ATTACHMENT_STORAGE_DIR` | 运行时附件目录，默认 `var/chat_attachments` |
| `CHAT_ATTACHMENT_MAX_BYTES` | 单附件大小上限 |
| `ENABLE_DEBUG_TRACE_API` | Trace 查询 API 开关 |
| `EXTERNAL_CONTEXT_PROVIDER` | 外部上下文提供方，默认 disabled |
| `TAVILY_*`, `WEATHER_TIMEOUT_SECONDS` | 可选外部上下文服务 |

生产环境必须覆盖示例 JWT 密钥和开发账户，运行时附件不得纳入 Git。

## Android 本机配置

`android/local.properties`：

```properties
sdk.dir=<android-sdk-path>
apiBaseUrl=http://127.0.0.1:8000/
attachmentPublicBaseUrl=
```

- `apiBaseUrl` 会写入 Debug BuildConfig，须以 `/` 结尾。
- `attachmentPublicBaseUrl` 仅在附件公网地址和 API 地址不同时填写。
- `installDebug` 会尝试运行 `adbReverseDebug`；编译任务不会自动要求设备。
- 该文件和签名配置不得提交。
