# 数据库参考

## 原则

云 PostgreSQL 是唯一事实源，pgvector 用于文本和图片向量检索。项目不依赖 SQLite、Room 或本地 PostgreSQL 作为业务数据替代。

## 迁移

迁移位于 `database/migrations/`：

| 文件 | 主要内容 |
| --- | --- |
| `006_user_memory.sql` | 用户偏好、Agent 记忆与相关数据 |
| `007_langgraph_checkpoint.sql` | LangGraph PostgreSQL checkpoint |
| `008_reviews_addresses_orders.sql` | 评价、地址与订单基础结构 |
| `009_users_account_nickname.sql` | 用户账户/昵称兼容字段 |
| `010_address_regions.sql` | 地址区域参考表 |
| `011_product_faqs_reviews.sql` | 商品 FAQ 与评价扩展 |
| `012_multimodal_product_chunks.sql` | 多模态商品 chunk |
| `013_product_images_vector_index.sql` | 商品图片向量索引 |
| `014_product_chunk_retrieval_facets.sql` | chunk 检索 facets |

按编号执行，并使用 `ON_ERROR_STOP`。应用启动不会自动迁移。

## 主要数据域

- 目录：products、SKUs、商品图片、属性、FAQ、评价与评分汇总。
- 搜索：product chunks、文本/视觉 embedding、检索 facets 和索引。
- 用户：账户、资料与认证相关字段。
- 聊天：`chat_sessions`、`chat_messages` 与会话附件引用。
- 记忆：`user_preferences`、`agent_memories`，必须按 `user_id` 隔离。
- 商业：购物车、用户地址、地址区域、订单及订单行。
- Agent：`agent_traces` 与 LangGraph checkpoint。

表的精确列定义以迁移 SQL 和 repository 查询为准。

## 向量

默认环境模板使用：

```text
EMBEDDING_DIMENSIONS=2048
EMBEDDING_VECTOR_TYPE=halfvec
EMBEDDING_INPUT_TYPE=multimodal
```

部署环境的模型输出维度、数据库列类型和索引必须一致。不要只修改环境变量而不迁移数据库，也不要在未重建数据和索引的情况下更换维度。

## 一致性与事实边界

- 商品卡必须按商品主键回查目录数据。
- 价格、库存、图片、SKU 与属性不能直接采用 LLM 输出。
- 检索 chunk 是证据索引，不应成为绕过主商品表的写入通道。
- 购物车、地址、订单、历史和记忆查询必须带用户边界。
- 缺失字段不做数据库外推断，API/UI 使用“未提供”或“不确定”。

## 备份与变更

执行迁移前创建可恢复备份，并确认目标环境。破坏性变更应通过新的向前迁移完成，提供数据回填与兼容窗口。数据库转储、真实数据样本、DSN 和证书不得提交到仓库。

## 只读验证

可通过健康检查和最小商品分页验证连接：

```text
GET /api/health
GET /api/products?page=1&page_size=1
```

发布烟测不执行购物车、地址、订单或记忆写入，也不调用 LLM/Embedding。
