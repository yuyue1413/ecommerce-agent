# Agent 与 RAG 架构

## 请求主链路

聊天入口 `backend/app/agent/services/chat_service.py` 负责创建/恢复会话、启动 Trace、调用图运行器并把输出转换为 SSE。业务规划与检索编排由 LangGraph 完成。

```mermaid
flowchart LR
    P["Unified Planning"] --> D{"Dispatch"}
    D -->|"静态 / 闲聊 / 越界"| C["Compose"]
    D -->|"文本购物"| B["Search Request Builder"]
    D -->|"图片购物"| I["Image Understand"]
    D -->|"购物车 / 对比 / 记忆"| G["Guard"]
    I --> V["Visual Category"] --> M["Constraint Merge"] --> B
    B --> G --> T["Registered Tool"]
    T --> R["Rerank / Validate"] --> C
    C --> E["Exit"]
```

清晰的购物请求可由规则高置信直达结构化搜索计划；模糊、上下文引用、图片、对比、购物车或主观请求可以进入 LLM 辅助规划。所有规划结果在分发前经过 Pydantic 校验，并设置超时与确定性降级。

## 图运行器

`backend/app/agent/graph/` 的职责：

- `runner.py`：调用图、流式输出、会话 thread 和 Trace 协调。
- `routing.py`：根据规范化状态选择节点。
- `checkpoint.py` / `checkpoint_codec.py`：LangGraph checkpoint 后端与安全编解码。
- `state.py` / `types.py`：共享图状态与类型。
- `nodes/`：规划、上下文、图片理解、约束合并、Guard、工具、重排、响应和退出节点。

登录与游客请求都使用 `session_id` 作为 LangGraph `thread_id`。当 PostgreSQL checkpoint 未启用时可使用内存后端，但业务数据仍来自云 PostgreSQL。

## 工具体系

所有工具：

1. 继承 `BaseTool`。
2. 通过 `ToolRegistry` 注册与查找。
3. 输入先通过 Pydantic schema 校验。
4. 只能调用 service 层函数。
5. 不允许直接执行未审计 SQL。

典型工具包括商品搜索/对比、购物车增删改查、用户记忆、时间、位置和天气。购物车写操作必须绑定已认证用户并验证所有权。

## RAG 检索

搜索门面位于 `backend/app/modules/search/rag_service.py`，内部职责拆到：

- `retrieval/recall.py`：多路召回。
- `retrieval/fusion.py`：候选去重与分数融合。
- `retrieval/policy.py`：阈值、回退与检索策略。
- `retrieval/response_builder.py`：商品/证据响应组装。
- `retrieval/cache.py`：可控缓存。
- `repositories/`：chunk 和 SQL 访问。

召回通道可包含文本向量、视觉文本向量、商品图片向量、关键词/目录、精确标题或标签、属性与同类目录回退。每个候选最终都要映射回真实商品记录；响应层不能使用生成内容覆盖数据库事实。

## 约束与事实守卫

- 当前用户输入的明确约束优先于历史软偏好。
- 类目必须映射到 `taxonomy_config.json` 的规范值，测试不会通过放宽标准化规则来规避错误。
- 硬约束、软偏好和负向约束分别保存；冲突需要澄清或降级说明。
- 商品名称、价格、图片、库存、SKU、评价和属性只来自数据库/RAG/业务 API。
- 无证据字段使用“未提供”或“不确定”。

## 多模态

图片附件先通过聊天附件 API 上传。启用 `ENABLE_IMAGE_UNDERSTANDING` 后，视觉模型只提取用于召回的颜色、风格、类目候选等线索；它不是商品事实源。图片向量与文本约束在 Search Request Builder 中合并，仍须经过 Guard、检索和结果校验。

## 记忆

- `user_preferences`：结构化偏好。
- `agent_memories`：长期 Agent 记忆。
- 内存按 `user_id` 隔离，游客不写云长期记忆。
- 记忆默认是软信号，不能覆盖用户本轮明确需求。
- 用户可通过注册工具读取、保存或删除自己的记忆。

## Trace

重要节点和工具写入 `agent_traces`，记录步骤名称、耗时、使用的工具、错误码和可解释摘要。Trace 不包含原始 prompt、密钥、完整图片 payload 或模型的私有推理过程。

启用 `ENABLE_DEBUG_TRACE_API=true` 后，可通过 `/api/debug/traces/{trace_id}` 查看时间线；生产环境应结合访问控制谨慎开放。
