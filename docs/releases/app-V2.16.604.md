# Meta-DGTF App V2.16.604

## 内容

恢复 28f2f32c（2.16.593「remove 9 redundant blocks」）误删的 4 个执行器状态块 —— 后端接口与前端更新函数一直都在，只是查不到 DOM 节点而静默失效：

- `dgtf-agent-dsh-takeover-toggle`（启用 SA 接管开关）+ `dgtf-agent-dsh-takeover-out`（回显行）：切换即保存到 `/api/agent/config` 的 `dsh_takeover`；
- `sa-wf-jobs`（最近后台工作流）：取 `/api/super_agent/workflow_jobs`；
- `sa-dsh-reuse-status`（DSH 复用状态）：取 `/api/super_agent/acceptance`；
- `sa-jobs-status`（统一后台任务）：取 `/api/super_agent/jobs`。

全部放回 `#sa-dsh-config-sec`（执行器配置卡）。`app_selftest` 对应断言恢复「UI 可见 + 接线仍在」的严格口径。

## 门禁

- `app_selftest` 627/627；`fast_gate` 43/43。
