# App V2.11.145 发布说明

日期：2026-11-14
主题：DSH 恢复时活跃团队任务不再误杀

## 问题

DSH 短暂恢复会触发 recover_team_queue，把所有 submitting 任务置 failed：

team_agg.done: status=failed, error=dsh_recovered

正在执行的团队任务被误杀，无法完成。

## 修复

recover_team_queue 区分：

- 心跳/开始时间 180s 内的活跃任务 → pending，retry_count+1；
- 无心跳/陈旧任务 → failed；
- 最多重试 2 次。

## 验证

dsh_recovery 验收：

recovery.team = PASS

实测：

active submitting row → requeued
stale row → failed
POST /api/super_agent/dsh_recovery/recover:
  team_recovered = 2
  requeued = 2
  failed = 0

版本号 2.11.144 → 2.11.145，缓存标记 2.11.145-recovery-requeue。
