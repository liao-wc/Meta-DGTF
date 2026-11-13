# App V2.11.89 发布说明

日期：2026-11-13
主题：DSH 后台 Job 级状态采集

## 改动

- 解析 DSH session/page 的：
  - job/registered
  - job/settled
- 新增 /api/super_agent/dsh_jobs：
  - running_count
  - running
  - recent
  - overdue
  - max_wall_s
  - scanned
- 每个 job 包含：
  - kind / label / owner
  - started_at / finished_at / duration_s
  - status / detail
- watchdog 对超过 1800 秒的 overdue job 取消其所属 DSH 会话；
- health 新增 dsh_jobs 摘要；
- 验收新增 dsh_jobs.snapshot；
- 版本号 2.11.88 → 2.11.89，缓存标记 2.11.89-dsh-jobs。

## 验证

- /api/super_agent/dsh_jobs 实测：
  - ok=true
  - running_count=0
  - scanned=1495
  - max_wall_s=1800
  - recent 返回 pwsh 已完成 Job
- super_agent_runtime_check.py 全部 PASS
- UI contract 接口检查加入 dsh_jobs
