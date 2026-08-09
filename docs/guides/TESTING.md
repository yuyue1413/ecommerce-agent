# 测试指南

## 后端测试

```bash
cd backend
python -m compileall -q app tests scripts
python -m pytest -q
```

测试目录包括：

- `tests/architecture/`：分层依赖、薄入口等架构约束。
- `tests/contract/`：关键路由集合与 OpenAPI 兼容。
- `tests/test_sse_contract.py`：SSE v2 事件与信封。
- `tests/test_tool_registry.py` / `test_agent_tools.py`：工具注册、校验与服务边界。
- RAG/规划/上下文/多模态测试：召回、融合、约束、降级和事实守卫。
- commerce/users/memory 测试：鉴权、所有权、地址、订单和用户隔离。

静态检查：

```bash
ruff check app tests scripts
ruff format --check app tests scripts
```

后端单测默认不应依赖真实 LLM 或写入云数据库。涉及 SQL 的测试优先验证查询结构、参数和边界。

## Android 测试

```bash
cd android
./gradlew compileDebugKotlin
./gradlew testDebugUnitTest
./gradlew lintDebug
./gradlew assembleDebug
```

- repository 测试验证 DTO/领域映射与 API 契约。
- ViewModel 测试验证 Intent → state、附件上传、流事件、购物车反馈和 Trace。
- 纯函数测试覆盖聊天展示映射、推荐文本解析与占位符处理。
- Lint 会解析 androidTest 依赖，因此首次运行需要访问 Google Maven 和 Maven Central。

若本机用户级 Gradle 配置了失效代理，可临时在命令行覆盖；不要修改仓库配置或把个人代理地址提交：

```powershell
.\gradlew.bat '-Dhttp.proxyHost=127.0.0.1' '-Dhttp.proxyPort=<port>' `
  '-Dhttps.proxyHost=127.0.0.1' '-Dhttps.proxyPort=<port>' lintDebug
```

## 契约验收

发布前至少确认：

1. `/api/health` 和 `/openapi.json` 可访问。
2. 关键 REST 路径未删除或改名。
3. SSE 事件仍为 `start/status/message/cards/clarification/compare_table/cart_update/trace_ref/done/error`。
4. `event:` 与 JSON `type` 一致。
5. Android 能原生渲染 message、cards、澄清、对比、购物车和 Trace。
6. `ToolRegistry` 中没有绕过 service 的工具。

## 只读云烟测

只读烟测允许启动配置了本地 `.env` 的 FastAPI，检查：

- `GET /api/health`
- `GET /openapi.json`
- `GET /api/products?page=1&page_size=1`

烟测不调用 LLM/Embedding，不执行购物车、地址、订单或记忆写入。

## 发布检查

```bash
python scripts/verify_repository.py
git status --short
```

脚本检查 Markdown 本地链接、禁止跟踪的路径和常见敏感文件名。发布前还应检查 Git 历史中的大对象与密钥模式。
