# Meta-DGTF App V2.16.176

## 新增（SA 专属）

- SA 自主任务面板增加“快动作”：
  状态 / 窗口 / 进程 / 磁盘 / CPU·内存 / 最新报告。
  只填入目标与确定性 actions，不自动执行；权限固定只读。
- 本地优先路由：
  新增 `local_first` 预算模式；
  本地动作/引擎/任务/本地模型加权，云端仅兜底；
  当前 .env 已设置 DGTF_BUDGET_MODE=local_first、DGTF_LOCAL_BONUS=2.0。

## 实测
```text
local_first 链示例：
  engine → mission → remote → dsh → ...

普通模式未改动。
```