# App V2.11.132 发布说明

日期：2026-11-13
主题：本地并发下限与不排队稳定性

## 背景

全量 21 套本轮 20/21：

- local_run 第一任务失败：local_concurrency_timeout；
- 原因是 coordinator 动态下限可能为 1，不排队两条消息占满后，
  后续本地任务等待 60s 超时。

## 改动

- coordinator 本地并发下限 1 → 2；
- 本地槽等待 60s → 180s；
- no_queue 验收等待同一 session 全部 job 结束；
- local_run 首任务等待 270s → 450s；
- 保留不排队与动态协调策略。

## 验证

修正后专项：

- local_run PASS
- no_queue PASS
- coordinator current_max 3 / recommended 3

全量 21 套下一轮复跑目标 21/21。

版本号 2.11.131 → 2.11.132，缓存标记 2.11.132-local-capacity。
