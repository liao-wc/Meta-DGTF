# 新目标第4轮：反馈沉淀为项目规则

## 新增

- scripts/derive_project_rules.py。
- 读取 project_learning_history.jsonl，派生确定性规则。
- 规则写入 dgtf_memory/learning/project_rules.jsonl（去重）。
- 输出 docs/reports/project_rules_latest.json。

## 本次派生

- rule-coverage-gap-5d9fe133：
  dsh_mcp 覆盖缺口连续4次 → 标记待直接验证门，不在常规链路重复重试。
- feedback-stall：未触发（未达3个连续零增量快照）。
- pending-rise / steady-state：未触发。

## 状态

- App 2.16.247。
- 项目学习闭环新增“规则沉淀”层。