# 排障指南

## 建议顺序

1. 记录失败入口、HTTP 状态、SSE 事件类型或 Gradle 任务名。
2. 先检查本地配置是否加载，再检查网络与依赖服务。
3. 使用健康检查、OpenAPI 和只读商品列表缩小范围。
4. 对 Agent 问题查看 Trace 摘要和对应阶段超时。
5. 修复后运行最小相关测试，再运行完整测试。

不要把 `.env`、Authorization、数据库 DSN、用户附件或原始视觉 payload 复制到公开报告。

## 后端无法启动

检查：

- 当前目录是否为 `backend/`，导入命令是否为 `app.main:app`。
- Python 是否为 3.11，依赖是否安装完整。
- `backend/.env` 是否从 `.env.example` 创建。
- `POSTGRES_HOST/PORT/DB/USER/PASSWORD`、云数据库白名单与网络是否正确。
- 迁移是否按顺序执行。

可先运行：

```bash
python -m compileall -q app
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

## 健康检查正常但商品为空

- 调用 `GET /api/products?page=1&page_size=1` 确认目录数据。
- 检查商品是否启用、SKU/图片是否存在。
- 检查 pgvector 扩展、商品 chunk 和图片向量迁移。
- 运行 `backend/scripts/check_embedding_availability.py` 或只读检查脚本时，不要在公开输出中包含凭据。

## Agent 返回降级内容

按 Trace 阶段检查：

- planning：LLM 连接、结构化输出校验、混合路由阈值。
- context/memory：登录身份、`user_id` 隔离、阶段超时。
- search：规范类目、硬/软/负向约束、召回通道是否有候选。
- rerank/compose：证据是否足够、首个 delta 超时、模型可用性。

降级不应默认把所有请求当成购物，也不能虚构商品事实。

## 图片检索失败

1. 确认 `/api/chat/attachments` 返回可访问 URL。
2. 检查附件大小是否超过 `CHAT_ATTACHMENT_MAX_BYTES`。
3. 确认 `ENABLE_IMAGE_UNDERSTANDING` 与 `VISION_LLM_*`。
4. 检查图片向量覆盖率与 `EMBEDDING_DIMENSIONS`/向量类型。
5. 视觉模型只提供召回线索；最终商品仍必须来自数据库。

## SSE 显示异常

- `event:` 必须和 JSON `type` 相同。
- 文本 delta 必须是 `message` + `data.mode="delta"`。
- 商品卡事件名必须是 `cards`。
- 代理服务器需关闭不合适的响应缓冲，并放宽流式空闲超时。
- Android 日志中若只收到半个 JSON，检查 SSE 客户端是否按事件边界拼接。

## Android 无法连接本机后端

- 后端监听 `0.0.0.0:8000` 或至少本机地址。
- `android/local.properties` 的 `apiBaseUrl` 以 `/` 结尾。
- 模拟器可执行 `adb reverse tcp:8000 tcp:8000`。
- 真机不能直接使用真机自己的 `127.0.0.1` 访问电脑。
- HTTP 明文只用于本地调试；生产使用 HTTPS。

## Gradle 下载失败或指向 127.0.0.1 错误端口

Gradle 会读取用户级 `gradle.properties` 中的 `systemProp.http.proxy*` 和 `systemProp.https.proxy*`。如果代理已关闭，会出现 `Connection refused`。

- 优先修正或临时覆盖用户级代理，不修改仓库文件。
- 检查 Google Maven、Maven Central 和 Gradle Distribution 是否可访问。
- 首次 `lintDebug` 还会解析 androidTest classpath，可能下载额外依赖。

## 文档或发布检查失败

运行：

```bash
python scripts/verify_repository.py
git status --short
```

- 失效相对链接：修正目标路径或大小写。
- 禁止文件：取消 Git 跟踪，但可保留本地被忽略副本。
- 大对象：确认不是 APK、附件、数据库转储或原始诊断报告。
- 敏感内容：立即轮换凭据，再清理提交和远端缓存。

## 收集可公开的诊断信息

公开 Issue 只保留：版本/提交、复现步骤、预期与实际行为、脱敏错误码、相关 Trace 摘要和最小测试。原始搜索链路、视觉 payload、用户图片和云服务响应应保存在被忽略的 `local-artifacts/` 中。
