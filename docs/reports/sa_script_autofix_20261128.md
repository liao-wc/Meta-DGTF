# SA 自主修复运维脚本解码风险（2026-11-28）

## 修补文件

1. `scripts/apply_update.py`
   PowerShell 更新脚本 subprocess 捕获补 encoding/errors。
2. `scripts/release_readiness.py`
   git tag 捕获补 encoding/errors。
3. `scripts/hybrid_deploy.py`
   hybrid watchdog --once 捕获补 encoding/errors。

## 验证

- 三处补丁：ok=true / stop_reason=ok
- 三文件 py_compile：PASS

## 累计

SA 动作层已修复真实源码/脚本 subprocess 解码风险：

- watchdog.py：1
- acceptance_stall_guard.py：3
- code_gate.py：1
- audit_recorder.py：1
- workbuddy_skills.py：1
- agent_repair.py（super_agent）：2
- agent_repair.py（dgtf_engine）：2
- apply_update.py / release_readiness.py / hybrid_deploy.py：3

合计：14 处
