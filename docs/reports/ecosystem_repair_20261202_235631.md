# 生态闭环修复计划

- 平衡：65/100 degraded
- 离线节点：dsh
- 降级节点：guard

## 动作
- [安全] app_restart_hot → 记录并人工复核
- [安全] evidence_failed → 在冷却后刷新对应证据
- [安全] evidence_stale → 在冷却后刷新对应证据
- [安全] evidence_stale → 在冷却后刷新对应证据
- [安全] evidence_failed → 在冷却后刷新对应证据

## 已执行安全动作
- {"action": "ensure_file", "path": "agent_traces/events.jsonl"}
- {"action": "ensure_file", "path": "learning/research_notes.jsonl"}
- {"action": "ensure_file", "path": "learning/lessons.jsonl"}
- {"action": "dsh_health_probe", "ok": true, "state": "ok"}
