# App 2.10.25

日期：2026-11-11
类型：PATCH

## 主题

MALFORMED_RESPONSE 自动重试并继续任务。

## 改动

- 前端检测 MALFORMED_RESPONSE / invalid JSON / tool input invalid。
- 自动重试最多 2 次，不需要用户手动重启。
- 保留 DSH 自动重试和统一内核回落。
- 保留 agent_loop 硬超时兜底。

## 验证

- App 全量检查 PASS
- Super Agent E2E PASS
- v2main UI E2E PASS
- App 版本一致性 PASS
