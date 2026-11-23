# 深度应用：自主循环端到端

问题：目标如何从选择、审批、执行、校验走到完成？

## 模块路径

- dgtf_super_agent/src/autonomy/loop.py：类 AutonomyLoop
- dgtf_super_agent/src/autonomy/goal_store.py：类 GoalStore
- dgtf_super_agent/src/autonomy/policy.py：类 Policy
- dgtf_super_agent/src/autonomy/safety.py：类 ApprovalStore、SafetyGate

## 分析
- 这些模块按路径顺序交接；关键状态与审批点在各自深读笔记中。
- 本单元不重复读取全部源码，只验证跨模块交接与职责边界。

## 验证问题

- 哪个模块负责持久状态？
- 哪个模块负责审批/安全？
- 失败时在哪一层留下证据？