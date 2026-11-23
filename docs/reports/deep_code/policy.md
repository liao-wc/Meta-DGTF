# 底层原理深读：policy

- 文件：dgtf_super_agent/src/autonomy/policy.py
- 行数：198
- 角色：目标策略：显式来源、积压/传感器异常提议、失败冷却、任务构建

## 关键符号

- class Policy：
  - __init__()
  - backlog()
  - _pending_titles()
  - _failed_titles()
  - propose()
  - next_goal()
  - build_task()
  - status()

## 调用关系

- Policy → Path, _failed_titles, _pending_titles, _strategic, add, any, append, backlog, chr, dict

## 状态与 IO

- dgtf_memory"
- dgtf_memory/dsh_guard.json
- dgtf_memory/super_agent_runs
- 读写信号：Path(、json.dump、json.loads

## 安全/恢复点

- gate

## 不变量

- 目标来源显式记录
- 6 小时内同名失败抑制
- 不隐藏策略新增目标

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