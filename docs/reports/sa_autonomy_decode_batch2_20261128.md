# SA 自主清理 subprocess 解码风险（第二批）

2026-11-28

## 本轮修复

通过 action_governor.file_patch：

1. `dgtf_super_agent/src/code_gate.py`
   subprocess(cmd, text=True, timeout=180) 补 encoding/errors。

2. `dgtf_super_agent/src/audit_recorder.py`
   ffmpeg subprocess 补 encoding/errors。

## 验证

- 两处补丁：ok=true，stop_reason=ok
- `python -m py_compile code_gate.py audit_recorder.py`：PASS

## 累计

本轮累计由 SA 动作层修复真实解码风险 6 处：

- watchdog.py：1
- acceptance_stall_guard.py：3
- code_gate.py：1
- audit_recorder.py：1

## 意义

SA 已能连续对真实源码执行：

```text
扫描 → 精确定位 → file_patch → py_compile 验证
```
