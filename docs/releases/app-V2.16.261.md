# Meta-DGTF App V2.16.261

## 任务恢复快车道

- 提取 _task_fast_lane_start 统一入口。
- POST /api/tasks 与 /api/tasks/<id>/retry 共用快车道。
- 取消的算术任务重试不再进入完整引擎。
