# App 2.4.14（2026-11-10，PATCH · 定时任务错过补偿）

## 主题

定时任务记录错过的执行轮次，并只补跑一次。

## 改动

- 新增 missed_runs / last_missed_at。
- 到期时按 interval 计算错过轮数。
- 补跑一次，不连续暴冲。
- 仍受 MAX_RUNNING=3 保护。

## 验证

- 错过补偿实测：next_run 提前 130s，missed=2，补跑一次 done
- App 版本一致性 PASS
- App 全量检查 PASS
- Super Agent E2E 8/8 PASS

## 回滚

- 移除 missed_runs 字段；缓存串回退 2.4.13。
