# 生态闭环修复计划

- 平衡：65/100 degraded
- 离线节点：dsh
- 降级节点：guard

## 动作
- [安全] app_cpu_high → 等待负载下降；暂停非必要本地任务
- [安全] app_flapping → 冷却：禁止继续重启，等待窗口收敛

## 已执行安全动作
- {"action": "ensure_file", "path": "agent_traces/events.jsonl"}
- {"action": "ensure_file", "path": "learning/research_notes.jsonl"}
- {"action": "ensure_file", "path": "learning/lessons.jsonl"}
- {"action": "cooldown_marker", "path": "dgtf_memory/autonomy/repair_cooldown.json"}
- {"action": "dsh_health_probe", "ok": true, "state": "ok"}
