# Meta-DGTF App V2.16.248

## autopilot 消费项目规则

- 读取 project_rules.jsonl active 规则。
- feedback-stall → 自动 self_feedback + self_cycle。
- coverage-gap → 保持直证门，不重复常规重试。
- pending-rise → 知识提案清理。
- 规则动作 6h 节流，新增 action=apply_rules。
