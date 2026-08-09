# API 参考

默认前缀为 `/api`，可通过 `API_PREFIX` 配置。具体 schema 以运行时 `/openapi.json` 为准。

## 健康与目录

| 方法 | 路径 | 说明 | 鉴权 |
| --- | --- | --- | --- |
| GET | `/api/health` | 应用与数据库健康状态 | 否 |
| GET | `/api/products` | 商品分页列表 | 否 |
| GET | `/api/products/{product_id}` | 商品详情 | 否 |
| GET | `/api/products/{product_id}/image` | 商品图片 | 否 |
| GET | `/api/products/{product_id}/reviews` | 商品评价 | 否 |
| PUT | `/api/products/{product_id}/reviews/me` | 新增/更新我的评价 | 是 |
| GET | `/api/rag/search` | 结构化商品检索 | 视实现参数 |

## 认证与用户

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| POST | `/api/auth/register` | 注册并返回访问令牌 |
| POST | `/api/auth/login` | 登录并返回访问令牌 |
| GET | `/api/users/me` | 当前用户资料 |
| PATCH | `/api/users/me` | 更新资料 |
| GET | `/api/users/me/preferences` | 偏好列表 |
| PUT | `/api/users/me/preferences/{key}` | 写入偏好 |
| DELETE | `/api/users/me/preferences/{key}` | 删除偏好 |

受保护接口使用：

```http
Authorization: Bearer <access-token>
```

## 聊天与历史

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| POST | `/api/chat/stream` | SSE v2 流式聊天 |
| POST | `/api/chat/attachments` | 上传聊天附件 |
| GET | `/api/chat/attachments/{attachment_id}` | 读取附件 |
| GET | `/api/chat/sessions` | 登录用户会话列表 |
| GET | `/api/chat/sessions/{session_id}` | 会话详情 |
| DELETE | `/api/chat/sessions/{session_id}` | 删除自己的会话 |

聊天请求包含消息、可选 `session_id`、澄清答案和附件。服务端使用 `session_id` 作为 LangGraph `thread_id`。

## SSE v2

每个事件必须同时满足：

```text
event: <event_name>
data: {"type":"<event_name>","data":{...}}
```

| 事件 | 用途 | 关键字段 |
| --- | --- | --- |
| `start` | 请求开始 | 会话/请求标识 |
| `status` | 阶段状态 | 状态文本或阶段 |
| `message` | 文本输出 | `content`, `mode="delta"` |
| `cards` | 商品卡 | 商品列表 |
| `clarification` | 需求澄清 | `question`, `options`, `groups` |
| `compare_table` | 商品对比 | `columns`, `rows`, `conclusion` |
| `cart_update` | 购物车结果 | 消息与购物车摘要 |
| `trace_ref` | Trace 引用 | `trace_id` |
| `done` | 正常完成 | 可为空对象 |
| `error` | 失败 | 结构化错误码与消息 |

禁止重新引入 `product_cards`。澄清响应可以保留扁平 `options`，同时提供 `groups` 供 Android 分组选择。

## 商业域

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/api/cart/items` | 当前用户购物车 |
| POST | `/api/cart/items` | 加入购物车 |
| PATCH | `/api/cart/items/{item_id}` | 修改数量 |
| DELETE | `/api/cart/items/{item_id}` | 删除条目 |
| GET | `/api/address-regions` | 地址区域参考数据 |
| GET | `/api/users/me/addresses` | 我的地址 |
| POST | `/api/users/me/addresses` | 新建地址 |
| PUT | `/api/users/me/addresses/{address_id}` | 更新地址 |
| DELETE | `/api/users/me/addresses/{address_id}` | 删除地址 |
| POST | `/api/orders` | 从当前用户数据创建订单 |
| GET | `/api/orders` | 我的订单列表 |
| GET | `/api/orders/{order_id}` | 我的订单详情 |

所有写操作都必须验证认证用户与资源所有权。

## Trace

启用 `ENABLE_DEBUG_TRACE_API` 后：

```http
GET /api/debug/traces/{trace_id}
```

响应是可解释的步骤时间线，不包含原始 chain-of-thought。

## 错误格式

HTTP 错误返回统一结构：

```json
{
  "code": "VALIDATION_ERROR",
  "message": "Validation error",
  "errors": []
}
```

验证错误使用 422；未认证/无权限、资源不存在和业务冲突使用对应 HTTP 状态码。SSE 流启动后的错误通过 `error` 事件返回。
