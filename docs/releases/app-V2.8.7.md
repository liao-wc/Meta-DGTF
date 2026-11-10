# App 2.8.7（2026-11-10，PATCH · 本地超时保护）

## 主题

本地模型 30s 超时，远程 60s，避免请求长时间挂起。

## 改动

- local timeout 30
- remote timeout 60
- 质量升级/本地重试同步
## 验证

- App/全检/UI E2E
