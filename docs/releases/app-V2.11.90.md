# App V2.11.90 发布说明

日期：2026-11-13
主题：DSH 后台 Job 定向取消

## 改动

- 新增 POST /api/super_agent/dsh_jobs/kill：
  - 参数 session_id / job_id
  - 调用 DSH jobController 的 job/kill
  - 返回 outcome/killed_at
- /api/super_agent/dsh_jobs 支持 ?session_id= 指定会话；
- watchdog 对 overdue job：
  - 优先 job/kill 定向取消；
  - 失败再 fallback 到 session/cancel；
- 验收新增：
  - dsh_jobs.snapshot
  - dsh_jobs.explicit_session
- 版本号 2.11.89 → 2.11.90，缓存标记 2.11.90-dsh-job-kill。

## 验证

实际后台 job 取消测试：

- 启动 pwsh 后台任务；
- App API 调用 job/kill；
- 返回 outcome=requested；
- Harness job 状态变为 killed；
- detail：killed before exit; cancelled by the user。

指定会话 dsh_jobs：

- session_id=session-e1e0aa52...
- ok=true
- scanned=1562
- recent 包含 completed 与 killed job

super_agent_runtime_check.py 全部 PASS
