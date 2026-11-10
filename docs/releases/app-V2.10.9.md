# App 2.10.9（2026-11-10，PATCH · 刷新与配置卡顿优化）

## 主题

会话列表只读最新一批；health 缓存 5s。

## 改动

- list_sessions 提前排序/截断
- health TTL 2s → 5s
## 验证

- /api/agent/sessions 1903ms → 147ms
- App/全检/UI E2E
