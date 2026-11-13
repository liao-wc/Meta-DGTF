# App V2.11.96 发布说明

日期：2026-11-13
主题：每 Ticket 独立 Worker 工作目录

## 改动

- 新增：

  dgtf_memory/super_agent_workers/<ticket_id>/

- 创建 Ticket 时：
  - 建目录；
  - 写 meta.json：ticket_id/task/mode/created/status。
- 终态时：
  - 写 result.json：status/final/attempt/worker_dir/updated。
- run 记录 worker_dir；
- 新增 /api/super_agent/worker_workspaces：
  - 列出 ticket_id/worker_dir/task/status/has_result；
- health 新增 worker_workspaces.count；
- 验收新增：
  - worker.workspace
  - worker.workspaces_api
- 版本号 2.11.95 → 2.11.96，缓存标记 2.11.96-worker-workspaces。

## 验证

- Ticket 返回 worker_dir：
  dgtf_memory\super_agent_workers\sa-...
- result.json 已生成；
- worker_workspaces 接口返回目录与 has_result；
- super_agent_runtime_check.py 全部 PASS；
- super_agent_ui_contract_check.py 全部 PASS。
