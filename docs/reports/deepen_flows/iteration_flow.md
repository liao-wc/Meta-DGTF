# 深度应用：受控自我迭代闭环

问题：修改如何被隔离、测试、审批、合并或回滚？

## 模块路径

- dgtf_super_agent/src/self_iteration.py：函数 _now、_ensure、_path、_load、_save、_run
- dgtf_super_agent/src/autonomy/worktree.py：类 WorktreeManager
- dgtf_super_agent/src/autonomy/safety.py：类 ApprovalStore、SafetyGate

## 分析
- 这些模块按路径顺序交接；关键状态与审批点在各自深读笔记中。
- 本单元不重复读取全部源码，只验证跨模块交接与职责边界。

## 验证问题

- 哪个模块负责持久状态？
- 哪个模块负责审批/安全？
- 失败时在哪一层留下证据？