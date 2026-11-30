# Meta-DGTF App V2.16.215

## 本地动作快车道

- /api/super_agent/unified/run 收到显式 actions 清单且非 async 时，直接走 ActionsBackend。
- 跳过 L0-L10 无关预检；执行器仍做权限、路径、工作区校验。
- 保留 run 落库、attempts、timeline、plan、evidence 与 normalized 视图。
- 3 条只读动作并行执行，实测接口 384ms（原 84s）。

## 混合调度

- 只读动作并行、写操作串行屏障，结果顺序不变。
- 失败仍遇错即停。
