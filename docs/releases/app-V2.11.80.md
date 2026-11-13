# App V2.11.80 发布说明

日期：2026-11-13
主题：每 Ticket worker 租约与配额

## 改动

- 新增 Ticket worker 租约：
  - max_per_ticket = 1
  - 全局租约受本地并发上限约束
  - TTL = 180 秒
  - 最大年龄 = 1800 秒
- 本地任务入队时申请租约，worker 每 2 秒心跳续租；
- worker 结束、取消时释放租约；
- 配额失败返回：
  - ticket_quota_exceeded
  - global_worker_quota
- health/metrics 的 worker_slots 增加 leases 快照；
- 验收脚本增加 metrics.worker_leases 检查；
- 版本号 2.11.79 → 2.11.80，缓存标记 2.11.80-ticket-lease。

## 验证

super_agent_runtime_check.py 全部 PASS：

- health.worker_slots.leases：
  max_per_ticket=1, ttl_s=180, max_age_s=1800, active=0
- metrics.worker_leases 正常
- ticket duration、outbox sent 继续通过

租约配额单元验证：

- 第一次 acquire ok
- 第二次同一 ticket 返回 ticket_quota_exceeded
- heartbeat 成功
- release 后 active=0
