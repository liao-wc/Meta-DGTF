# App V2.11.84 发布说明

日期：2026-11-13
主题：重启后的孤儿 Ticket 自动恢复

## 问题

服务重启后，统一控制里的 local running/queued 可能没有对应 worker：

- 最新任务永久显示“运行中”；
- 历史 entry 仍为 running；
- 手动 recover 返回 already_running，不会重提。

## 改动

- watchdog 每轮先执行 local Ticket 协调：
  - 若存在活动 worker/队列 → 跳过；
  - 若历史最后一条 done → 回填 done/final；
  - 若历史最后一条 error/timeout/interrupted/canceled → 回填终态；
  - 若历史 running 且超过 10 秒无 worker → 标记 interrupted；
  - 标记后进入 unified_recover，自动换会话重提；
- 版本号 2.11.83 → 2.11.84，缓存标记 2.11.84-orphan-recovery。

## 验证

孤儿恢复单元验证：

- action = orphan_reconcile_recover
- status = interrupted
- needs_recovery = true
- 写入控制 1 次

super_agent_runtime_check.py 全部 PASS：

- health / worker slots / lifecycle
- tickets / metrics / leases
- mandates
- outbox sent + file delivery
- total_store 计数正常
