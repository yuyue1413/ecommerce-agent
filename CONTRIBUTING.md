# 贡献指南

感谢参与会寻 Ecommerce Agent。请让每个变更保持可审查、可测试，并尊重项目现有兼容性边界。

## 开始前

1. 阅读 [README](README.md)、[架构总览](docs/architecture/OVERVIEW.md) 和 [开发指南](docs/guides/DEVELOPMENT.md)。
2. 从最新 `main` 创建短生命周期分支。
3. 不要把真实 `.env`、数据库数据、用户附件、模型 payload 或本机配置加入 Git。

## 架构规则

- 后端遵循 `api → service → repository`；Agent 工具只能通过 service 调用业务能力。
- 聊天服务保持为 SSE/session/trace 薄入口，LangGraph 是主要编排器。
- 工具继承 `BaseTool`、通过 `ToolRegistry` 注册，输入使用 Pydantic 校验。
- Android 保持 Kotlin + Compose 原生 UI、feature-first 与 MVVM/MVI，不使用 WebView/H5。
- 云 PostgreSQL 是唯一事实源，不新增本地数据库依赖。
- 商品事实必须来自数据库、RAG 证据或业务 API；缺失字段使用“未提供/不确定”。

## 兼容性

除非变更提案明确说明并提供迁移方案，否则不得改变：

- 现有 HTTP 路径、字段、认证和状态码。
- SSE v2 信封、事件名与 Android 原生渲染行为。
- 数据库向量维度、现有迁移语义和云数据来源。
- Android `applicationId=com.qranger.ecommerceagent`。

## 测试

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
```

新增行为应带最小但充分的测试；API/SSE/数据库/运行时变更还要更新 README 和对应中文文档。

## 提交与 Pull Request

- 提交信息使用清晰的祈使句或 Conventional Commits 风格。
- 一个提交只承载一个可解释主题。
- PR 描述包含背景、行为变化、兼容性、测试结果和必要截图。
- 不提交生成的 APK/AAB、构建目录、诊断原文或数据库转储。

安全问题不要创建公开 Issue，请按 [SECURITY.md](SECURITY.md) 私下报告。
