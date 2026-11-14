# App V2.11.236 发布说明

日期：2026-11-15
主题：orphan worker 宽限 300s→900s

## 修复

- orphan reconcile 对 queued/running 的宽限从300s提升到900s；
- 与本地任务中断宽限一致；
- 避免长任务在 control.updated 未刷新时被误判 worker 丢失，
  导致 ticket first=interrupted、local_run 重试。

## 验证

- local_run 专项 PASS，timings total=190.6s。

版本号 2.11.235 → 2.11.236。
