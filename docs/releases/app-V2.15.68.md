# App V2.15.68（2026-11-20）

## 长任务 App 重启自动恢复
- App 启动后 5s 扫描 long_tasks/progress。
- 仅处理：status=running、updated 3–900s、state.next < total。
- 自动调用「长任务续跑 <id> 确认执行」，无需人工。
- 恢复日志：dgtf_memory/long_tasks/recovery.log。
- 实机：10 步任务 step 2 时杀 App → supervisor 拉起 → auto-resume → 10/10 done。

## 验证
- auto recovery PASS
## 90 步不间断 Soak（补充）
- 90 × test_sa_core 单任务连续执行，1433.0s（23.9min）。
- 结果 done 90/90；期间 supervisor 未重启 App（长任务保护生效）。
- 证据：docs/reports/long_task_soak_90_uninterrupted_20261120.json
- 说明：LLM 规划器 source_delivery 扩展再次尝试，实机超时，未上线；已回滚。

## 120 步 + App 自动重启恢复（补充）
- 120 × test_sa_core；执行到 step 6 时 App 于 09:33:42 被外部重启。
- recovery.log：09:33:50 auto-resume lt-267a41ef next=6 age=10s。
- 自动续跑至 120/120 done（10:03:36）。
- 实际墙钟约 31.5min，含一次 App 重启；任务本身 120 步全部完成。
- 证据：docs/reports/long_task_soak_120_auto_recovered_20261120.json
