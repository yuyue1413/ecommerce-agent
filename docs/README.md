# 项目文档

本目录保存会寻 Ecommerce Agent 的公开技术文档。所有运行时接口、数据库或 SSE 变更都应同步更新 README 与对应文档。

## 架构

- [架构总览](architecture/OVERVIEW.md)：系统边界、后端分层、Android 分层和关键数据流。
- [Agent 与 RAG](architecture/AGENT_AND_RAG.md)：LangGraph、工具体系、检索链路、记忆与 Trace。

## 指南

- [开发指南](guides/DEVELOPMENT.md)：本地环境、编码约束与常用流程。
- [测试指南](guides/TESTING.md)：后端、Android、契约与发布检查。
- [部署指南](guides/DEPLOYMENT.md)：云数据库迁移、后端部署、Android 构建和发布核对。
- [排障指南](guides/TROUBLESHOOTING.md)：数据库、Agent/RAG、图片、SSE 与 Gradle 常见问题。
- [演示指南](guides/DEMO.md)：建议的端到端演示场景与验证点。

## 参考

- [API 参考](reference/API.md)：REST、SSE v2、鉴权与错误格式。
- [数据库参考](reference/DATABASE.md)：迁移、主要表、向量与数据边界。
- [配置参考](reference/CONFIGURATION.md)：后端环境变量和 Android 本机配置。

返回 [项目 README](../README.md)。
