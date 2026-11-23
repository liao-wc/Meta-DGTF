# 底层原理深读：safety

- 文件：dgtf_super_agent/src/autonomy/safety.py
- 行数：203
- 角色：安全/审批层：不可逆动作分类、ApprovalStore 幂等审批、SafetyGate 裁决

## 关键符号

- class ApprovalStore：文件持久审批门。key=goal_id；同一目标 attempt 内幂等。
  - __init__()
  - _load()
  - _find()
  - request()
  - get()
  - get_for_goal()
  - decide()
  - consume()
  - pending()
- class SafetyGate：执行前门禁：check 后要么 allow，要么 blocked（含 approval 记录）。
  - __init__()
  - check()
  - summary()
- def _text_of(goal, action)
- def classify(goal, action)：返回 {irreversible, matches, risk}。纯函数，判据可直接测。
- def _atomic_write(path, data)

## 调用关系

- _text_of → ApprovalStore, Path, PermissionError, RLock, _atomic_write, _find, _load, _text_of, any, append
- classify → ApprovalStore, Path, PermissionError, RLock, _atomic_write, _find, _load, _text_of, any, append
- _atomic_write → ApprovalStore, Path, PermissionError, RLock, _atomic_write, _find, _load, _text_of, any, append
- ApprovalStore → ApprovalStore, Path, PermissionError, RLock, _atomic_write, _find, _load, _text_of, any, append
- SafetyGate → ApprovalStore, Path, PermissionError, RLock, _atomic_write, _find, _load, _text_of, any, append

## 状态与 IO

- dgtf_memory"
- dgtf_memory/autonomy/approvals.json`，脱离
- 读写信号：Path(、json.dump、json.loads、os.replace、write_text

## 安全/恢复点

- Approval
- Gate
- Safety
- approval

## 不变量

- 同 goal+签名 pending/approved 幂等
- rejected 绝不调用 runner
- 批准后 consume 防重复执行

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