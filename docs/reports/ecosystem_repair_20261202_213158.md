# 生态闭环修复计划

- 平衡：65/100 degraded
- 离线节点：dsh
- 降级节点：guard

## 动作
- [安全] app_restart_hot → 记录并人工复核
- [安全] external_automation_action → 检查外部动作记录；不可逆动作保持人工门

## 已执行安全动作
- {"action": "ensure_file", "path": "agent_traces/events.jsonl"}
- {"action": "ensure_file", "path": "learning/research_notes.jsonl"}
- {"action": "ensure_file", "path": "learning/lessons.jsonl"}
- {"action": "dsh_health_probe", "ok": true, "state": "ok"}
