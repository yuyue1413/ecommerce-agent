# 部署指南

## 发布拓扑

推荐将 FastAPI 部署到可访问云 PostgreSQL 和模型服务的受控环境，Android 通过 HTTPS 访问公开 API。附件目录是运行时存储，不应由 Git 发布；生产环境可将附件服务替换为受控对象存储，但必须保持 API 字段兼容。

## 数据库

1. 为目标云 PostgreSQL 建立备份。
2. 确认 pgvector 扩展可用。
3. 按编号执行 `database/migrations/`。
4. 使用 `ON_ERROR_STOP`，任一迁移失败即停止。
5. 验证向量维度、索引、用户记忆、checkpoint、评价、地址与订单表。

应用启动不会自动执行迁移。

## 后端

```bash
cd backend
python -m pip install --no-cache-dir -r requirements.txt
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
```

生产环境建议：

- 使用进程管理器或容器编排提供重启、健康检查和日志采集。
- 只通过密钥管理服务注入 `.env` 等价配置。
- 对外使用 HTTPS 与反向代理，并设置合理的 SSE 空闲超时。
- 将 `/api/debug/traces/*` 默认关闭或限制访问。
- 限制 CORS、附件大小与数据库连接池，结合实际部署覆盖默认值。
- 日志不得记录 Authorization、数据库密码、模型密钥或完整用户图片。

## Android

调试构建：

```bash
cd android
./gradlew clean lintDebug testDebugUnitTest assembleDebug
```

正式发布前需要在独立发布流程中配置签名、版本号和生产 `apiBaseUrl`。密钥库、密码与签名配置不得提交。当前仓库 CI 只验证 Debug 构建，不发布 APK/AAB。

## GitHub 发布检查

- 分支只包含干净公开历史。
- 远端目标与分支明确，不使用 force push。
- `.env`、`local.properties`、附件、诊断原文、构建产物、数据库转储均未跟踪。
- README 徽章和文档链接有效。
- 后端与 Android CI 均为绿色。
- `LICENSE`、`CONTRIBUTING.md`、`SECURITY.md` 存在。

## 回滚

应用代码可以回滚到上一个已验证提交。数据库迁移应优先采用向前修复迁移；不要在不确认数据影响的情况下直接删除表或列。发生安全泄漏时先轮换凭据，再清理公开历史和缓存。
