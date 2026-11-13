# App V2.11.77 发布说明

日期：2026-11-13
主题：Ticket 独立持久化与 Outbox 投递确认

## 改动

- total_store.sqlite3 新增两张表：
  - tickets：统一任务独立持久化；
  - outbox：结果投递记录。
- 统一控制写入时同步 ticket：
  - ticket_id/task/mode/kind/status/stage
  - attempt/max_attempts/owner
  - local_session_id/dsh_session_id
  - created/updated/final/last_error
- 任务进入终态时写入 outbox result；
- /api/super_agent/unified/status 返回终态时标记 outbox sent；
- 新增接口：
  - GET /api/super_agent/tickets?limit=N
  - GET /api/super_agent/outbox?limit=N
- 验收脚本新增 tickets.persisted 与 outbox.result 检查。
- 版本号 2.11.76 → 2.11.77，缓存标记 2.11.77-ticket-outbox。

## 验证

super_agent_runtime_check.py 全部 PASS：

- health.ok=true
- quick_answer.done=true
- ticket_stage=done, attempt=1, max_attempts=2
- tickets.persisted=true
- outbox.result status=sent
- total_store counts 包含 tickets=1，outbox_pending=0
