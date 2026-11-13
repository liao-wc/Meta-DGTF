# App V2.11.135 发布说明

日期：2026-11-13
主题：团队任务陈旧回收阈值修复

## 问题

团队综合任务被队列回收标记为 stale_submitting：

- 任务实际仍在运行；
- watchdog 180s 回收阈值过低；
- team_aggregation 实测约 419s，被误杀。

## 修复

- watchdog 回收阈值 180s → 900s；
- _closed_loop_queue_recover_stale 默认 600s → 900s；
- old_age 1800s 保留；
- 仍保留真正卡死任务的回收能力。

## 验证

- 团队综合任务不再在 180s 被误杀；
- 需复测 team_aggregation 与全量 22 套。

版本号 2.11.134 → 2.11.135，缓存标记 2.11.135-stale-recover。
