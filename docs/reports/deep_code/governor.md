# 底层原理深读：governor

- 文件：dgtf_app/super_agent_governor.py
- 行数：101
- 角色：Super Agent 治理提示：路由、预算、记忆/技能召回与系统提示构建

## 关键符号

- def _safe(text, limit)
- def classify(task)
- def _memory_block(task)
- def build(task, root)

## 调用关系

- _safe → GlobalMemory, _memory_block, _safe, any, append, budget_stats, classify, enumerate, get, int
- classify → GlobalMemory, _memory_block, _safe, any, append, budget_stats, classify, enumerate, get, int
- _memory_block → GlobalMemory, _memory_block, _safe, any, append, budget_stats, classify, enumerate, get, int
- build → GlobalMemory, _memory_block, _safe, any, append, budget_stats, classify, enumerate, get, int

## 状态与 IO

- 读写信号：Path(

## 安全/恢复点

- budget
- verif

## 不变量

- 记忆/技能仅作提示需重验
- token/调用预算约束
- 危险操作提示审批

## 深读问题

- 主调用链如何从入口走到状态写入？
- 哪些地方做审批/安全/恢复保护？
- 哪些不变量必须一直成立？
- 它失败时如何回滚或留下证据？

## 验证

- py_compile：PASS
- 边界：只读 AST/静态分析；未执行项目业务代码。