# 开发指南

## 环境准备

后端使用 Python 3.11。Android 使用仓库内 Gradle Wrapper，CI 使用 JDK 21，模块 JVM toolchain 为 17。数据库必须是启用 pgvector 的云 PostgreSQL。

```bash
cd backend
python -m venv .venv
source .venv/bin/activate  # Windows PowerShell: .\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
cp .env.example .env
```

真实密钥只写入本地 `backend/.env`。Android 本机地址只写入 `android/local.properties`。

## 后端开发

启动：

```bash
cd backend
python -m uvicorn app.main:app --reload
```

依赖方向：

```text
API -> Service -> Repository
Chat Service -> Agent Graph -> Registered Tool -> Service
```

- 新路由放入对应业务模块的 `api.py`，再由 `app/api/routes.py` 聚合。
- 业务规则放 service；SQL 放 repository。
- Agent 工具必须继承 `BaseTool`、注册到 `ToolRegistry` 并使用 Pydantic 输入。
- 聊天入口保持薄，不把规划、检索或响应拼装重新塞回 `chat_service.py`。
- 新增环境变量时同步修改 `backend/.env.example` 与 [配置参考](../reference/CONFIGURATION.md)。
- API、SSE、数据库或运行时变更必须同步修改 README 与相关文档。

## Android 开发

```bash
cd android
./gradlew compileDebugKotlin
```

- UI 必须使用 Kotlin + Compose 原生实现。
- Contract/ViewModel/UI 归入对应 `feature/<name>/`。
- 共享主题和通用组件归入 `core/designsystem/`。
- 网络 DTO 与实现放 `data/`，领域模型和接口放 `domain/`。
- ViewModel 是状态入口；可复用映射和纯函数应抽到独立文件并补单测。
- 保留 `AppContainer` 依赖装配，不在局部改动中混入 Hilt 迁移。
- `applicationId` 不得改变。

## 数据库开发

新迁移使用下一个连续编号，放入 `database/migrations/`。迁移应：

- 可在云 PostgreSQL 上显式执行。
- 避免依赖本地数据库。
- 对索引、向量类型与维度写清注释。
- 提供兼容已有数据的默认值或回填策略。
- 更新 [数据库参考](../reference/DATABASE.md) 和相关测试。

## 提交前

```bash
cd backend
python -m compileall -q app tests scripts
ruff check app tests scripts
ruff format --check app tests scripts
python -m pytest -q

cd ../android
./gradlew testDebugUnitTest lintDebug assembleDebug

cd ..
python scripts/verify_repository.py
git status --short
```

不要提交 `.env`、`local.properties`、令牌、证书、数据库转储、运行时附件、原始诊断报告、Gradle/Python 缓存或构建产物。
