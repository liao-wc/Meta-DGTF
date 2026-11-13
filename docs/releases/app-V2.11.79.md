# App V2.11.79 发布说明

日期：2026-11-13
主题：Ticket 耗时指标与 worker slot 遥测

## 改动

- tickets 表新增：
  - started_at
  - finished_at
  - duration_s
- Ticket 完成时自动计算执行时长；
- 本地 job 记录 ticket_id，可与 Ticket 关联；
- 新增 /api/super_agent/metrics：
  - total / completed / success_rate
  - p50_s / p95_s / avg_s
  - avg_attempts
  - status_counts / stage_counts
- /api/super_agent/health 新增 worker_slots：
  - max
  - in_use
  - active_local
  - queued
  - tickets
- 验收脚本新增 health.worker_slots 与 metrics.latency 检查；
- 版本号 2.11.78 → 2.11.79，缓存标记 2.11.79-metrics。

## 验证

super_agent_runtime_check.py 全部 PASS：

- health.worker_slots: max=2, in_use=0
- ticket duration_s 已写入
- metrics: total=3, completed=3, success_rate=1.0,
  p50_s=0.005, p95_s=0.005, avg_attempts=1.0
- outbox 仍为 sent
