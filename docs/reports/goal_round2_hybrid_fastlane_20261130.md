# 目标第2轮：串并混合与本地动作快车道

## 完成

- hybrid_exec 串/并/串并分段调度；只读并行、写串行屏障、顺序保持。
- ActionsBackend 接入；3 条只读动作实测后端 182ms。
- 显式 actions 列表走 fast lane，跳过无关预检；接口 84s -> 384ms。
- 后端路由不再 DSH 独占：本地动作优先本地执行器，DSH 只做适配任务与兜底。
- DSH 忙时 watchdog 跳过重活，tick 从 44s 降到秒级（cooldown 2.2s）。

## 测试

- test_hybrid_exec.py 3 passed
- test_dsh_isolated_priority.py 4 passed

## 实测

- 接口 384ms
- owner=sa_fast_lane, backend=actions, 3 条动作并行
