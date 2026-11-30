# 目标第2轮补充：串/并/串并智能调度

## 实现

- dgtf_super_agent/src/hybrid_exec.py：run_staged + describe。
- 只读动作按段并行；写/命令保持串行屏障；结果顺序不变。
- ActionsBackend 接入 hybrid_exec，返回阶段元数据。
- parallel_max 默认 4，最大 16。

## 测试

- test_hybrid_exec.py：3 passed
- test_dsh_isolated_priority.py：4 passed

## 路由

- 本地简单动作优先本地执行器；DSH 仅适配任务优先。
