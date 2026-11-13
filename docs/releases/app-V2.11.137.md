# App V2.11.137 发布说明

日期：2026-11-13
主题：DSH 恢复后团队任务自动重排队

## 改动

- 团队降级任务记录：
  - degraded_dsh=true
  - dsh_retry_pending=true
- DSH 恢复时自动重排队：
  - requeue_degraded_team()；
  - 状态置回 pending；
  - 最多重试 2 次；
  - 清空旧 fallback/answer，重新真实执行。
- dsh_recovery 验收新增 recovery.requeue。

## 验证

recovery.requeue = PASS

实测：

requeued = 1
status = pending
retry_count = 1
dsh_retry_pending = false

版本号 2.11.136 → 2.11.137，缓存标记 2.11.137-dsh-requeue。
