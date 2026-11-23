# 底层原理深读：loop

- 文件：dgtf_super_agent/src/autonomy/loop.py
- 行数：401
- 角色：自主循环调度器：传感器→策略→安全门/人类门→执行→校验→评审→写入记忆

## 关键符号

- class AutonomyLoop：
  - __init__()
  - _user_runner()
  - stopped()
  - paused()
  - _write_status()
  - _route_external()
  - _recover_stale_goals()
  - tick()
  - run()
  - status()
- def _wants_self_modify(goal)
- def run_once(root, tests, runner)

## 调用关系

- _wants_self_modify → AutonomyLoop, Budget, GoalStore, HumanChannel, MemoryStore, Path, Policy, Reviewer, SafetyGate, Verifier
- run_once → AutonomyLoop, Budget, GoalStore, HumanChannel, MemoryStore, Path, Policy, Reviewer, SafetyGate, Verifier
- AutonomyLoop → AutonomyLoop, Budget, GoalStore, HumanChannel, MemoryStore, Path, Policy, Reviewer, SafetyGate, Verifier

## 状态与 IO

- dgtf_memory"
- 读写信号：Path(、json.dump、json.loads、open(、os.replace、write_text

## 安全/恢复点

- Budget
- Gate
- PAUSE
- STOP
- Safety
- Verif
- approval
- budget
- gate
- heartbeat
- rollback
- safety
- stale
- verif

## 不变量

- 安全门在 store.start 之前裁决
- 审批只消费一次
- 校验失败不落 done
- 人类问题挂起后下一 tick 可恢复

## 深读问题

- 这个模块的核心类/对象是什么？
- 主调用链如何从入口走到状态写入？
- 它读写哪些持久状态？
- 哪些地方做审批/安全/恢复保护？
- 哪些不变量必须一直成立？
- 它失败时如何回滚或留下证据？

## 验证

- py_compile：PASS
- 边界：只读 AST/静态分析；未执行项目业务代码。