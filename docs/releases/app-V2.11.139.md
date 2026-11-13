# App V2.11.139 发布说明

日期：2026-11-14
主题：团队队列心跳回收

## 问题

团队任务长期停留在 submitting：

- 单派发 worker 卡住时，后续 pending 永远不执行；
- 仅按 started_at 判断，会误杀运行中的长团队任务；
- 仅按 900s 判断，卡住恢复太慢。

## 修复

- 团队派发行增加 heartbeat_at；
- worker 在预派发等待和子会话轮询期间每 10 秒刷新心跳；
- recover_stale 用 heartbeat_at 判断任务是否仍活着；
- 心跳超过 300s 才重排/失败；
- watchdog 回收阈值 900s → 300s。

## 效果

- 活跃团队任务不会因运行时间长被误杀；
- 真正卡死的 submitting 行 5 分钟内可自动回收；
- 后续 pending 任务不再被永久阻塞。

版本号 2.11.138 → 2.11.139，缓存标记 2.11.139-queue-heartbeat。
