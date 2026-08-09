# Demo 与验收

本文档用于连续演示和回归验证。所有商品、价格、图片和购物车数据必须来自数据库或后端接口响应。

## Demo 准备

1. 确认 `backend/.env` 已配置 `POSTGRES_*`、`EMBEDDING_*`、`LLM_*`。
2. 启动后端：

```powershell
cd backend
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

3. 如需演示 Trace Timeline，在 `backend/.env` 设置 `ENABLE_DEBUG_TRACE_API=true`。聊天气泡下方会出现可点击的 `trace:<suffix>` 链路入口，无需配置 token。
4. Android Debug 构建会自动尝试 `adb reverse tcp:8000 tcp:8000`。
5. 登录测试账号，确认购物车为空或记下已有数量。

## 演示主链路

1. 在聊天页输入“推荐手机”。
2. 点击澄清 chip，例如“拍照”。
3. 补充“预算 3000 以内”。
4. 查看商品卡片，点击“加入购物车”。
5. 打开购物车，确认数量角标、总数量和总价更新。
6. 回到聊天页输入“对比第1个和第2个”。
7. 查看原生横向滚动对比表。
8. 输入“把第一款加入购物车”。
9. 确认 SSE `cart_update` 后角标更新。
10. 在购物车页调整数量，再删除商品。
11. 点击助手消息气泡下方的 `trace:<suffix>`，查看 Agent 执行时间线。
12. 重启 App 后确认登录用户会话从云端恢复；退出登录后游客会话仍只显示本地记录。

## 核心测试问题

| 编号 | 问题 | 预期 |
| --- | --- | --- |
| 1 | 推荐手机 | 返回 `clarification`，询问预算和偏好 |
| 2 | 我预算 3000 以内，拍照好一点 | 返回 `cards`，不编造商品 |
| 3 | 推荐一款适合油皮的洗面奶 | 返回导购文本和商品卡片 |
| 4 | 不要含酒精的护肤品 | 明确含酒精的商品被排除 |
| 5 | 不考虑太贵的，200 元以内 | 应用价格过滤 |
| 6 | 对比第1个和第2个 | 返回 `compare_table` |
| 7 | 这个和第二个哪个好 | 基于最近商品卡追问或对比 |
| 8 | 把第一款加入购物车 | 登录后返回 `cart_update` |
| 9 | 把这个加购 | 有最近商品时加购第一款；没有上下文时追问 |
| 10 | 推荐不存在的冷门商品需求 | 返回谨慎兜底，不虚构商品 |
| 11 | 我更看重续航 | 继承同一会话上下文继续推荐 |
| 12 | 不含香精的敏感肌可用产品 | 排除明确命中香精的商品，未知字段谨慎表达 |
| 13 | 对比商品A和商品B | 能按名称解析或追问 |
| 14 | 购物车数量加 1 | Android 购物车页 PATCH 后总价同步 |
| 15 | 删除购物车商品 | Android 调 DELETE 后列表、总数量、总价同步 |

## 验收清单

- [ ] “推荐手机”返回主动澄清，不直接编造推荐。
- [ ] “不要含酒精的”不会推荐明确含酒精商品。
- [ ] Trace 开启后的普通推荐返回 SSE v2：`start/trace_ref/status/message/cards/done`。
- [ ] Trace 关闭后的普通推荐不发送 `trace_ref`，也不写入 `agent_traces`。
- [ ] 对比请求返回 SSE v2：`start/status/message/compare_table/done`，Trace 开启时额外包含 `trace_ref`。
- [ ] 登录后“把第一款加入购物车”返回 SSE v2：`start/status/message/cart_update/done`，Trace 开启时额外包含 `trace_ref`。
- [ ] 未登录加购返回友好提示，不写入开发用户购物车。
- [ ] 无法解析“这个”时返回 `clarification`。
- [ ] 商品卡片按钮可直接加购。
- [ ] 购物车角标与购物车列表总数量一致。
- [ ] 购物车总价等于当前价格乘以数量。
- [ ] 数量加减走 `PATCH /api/cart/items/{item_id}`。
- [ ] 删除走 `DELETE /api/cart/items/{item_id}`。
- [ ] 聊天页发送和流式回复时自动滚动到底部。
- [ ] Debug Trace 开启后可点击助手消息下方的 `trace:<suffix>` 查看 intent、工具、耗时和错误摘要。
- [ ] 登录用户聊天历史来自云端；游客聊天历史继续本地保存，二者不自动合并。
- [ ] RAG 无结果时返回谨慎兜底，不出现严重幻觉。
- [ ] Demo 主链路连续演示 3 次不崩溃，UI 不重叠。

## 稳定性观察

- 聊天流式回复时窗口自动滚动到底部。
- 无结果时回复谨慎兜底，不出现数据库外商品。
- 后端日志出现 HTTP 耗时、RAG 耗时、intent 和首 token 记录。
- 连续完整演示 3 次 App 不崩溃，UI 不重叠。

## v1.1 Memory And Clarification Demo

1. Login in Android.
2. Send: `记住我不喜欢酒精`.
3. Send: `推荐洗面奶`.
4. Confirm Trace shows `memory_load` and that recommendation excludes products that explicitly contain alcohol.
5. Send: `我想要一个好用的手机`.
6. Confirm Android shows grouped choices for budget and requirement, each with a custom option.
7. Submit choices such as `预算：2000-4000，要求：追求性能`.
8. Confirm the same chat session continues and product cards are rendered natively.
