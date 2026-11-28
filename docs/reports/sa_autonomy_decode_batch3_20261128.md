# SA 自主清理解码风险（第三批）

2026-11-28

## 本轮修复

通过 action_governor.file_patch：

1. `dgtf_super_agent/src/workbuddy_skills.py`
   markitdown subprocess 补 encoding/errors。
2. `dgtf_super_agent/src/dgtf_v2_port/agent_repair.py`
   git apply --check 补 encoding/errors。
3. `agent_repair.py`
   git apply 补 encoding/errors。

## 验证

- 三处补丁：ok=true，stop_reason=ok
- `py_compile workbuddy_skills.py agent_repair.py`：PASS

## 累计

SA 动作层已修真实解码风险 9 处：

- watchdog.py：1
- acceptance_stall_guard.py：3
- code_gate.py：1
- audit_recorder.py：1
- workbuddy_skills.py：1
- agent_repair.py：2
