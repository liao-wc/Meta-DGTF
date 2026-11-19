# App V2.15.60（2026-11-20）

## 长任务步骤进度（后端）
- 长任务每步写入 dgtf_memory/long_tasks/progress/<id>.json。
- 新增 GET /api/super_agent/long/progress?id=，返回 status/step/total/op/lines。
- 失败和完成都会保留进度快照；状态清理不影响进度目录。
- 单测：长任务完成后 progress status=done · step=2/2。
- 证据：docs/reports/long_task_progress_api_20261120.json（failed/done 两份快照）。

## 边界
- UI 续跑面板仍展示 status/final；未做步骤级 UI 渲染。