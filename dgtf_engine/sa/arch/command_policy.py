# -*- coding: utf-8 -*-
"""统一命令执行策略：whitelist 与 DSec-lite sandbox 同入口。"""
from __future__ import annotations

from pathlib import Path


def execute(command: str, *, root=".", mode: str = "auto",
            execute_it: bool = False, stdin: str = "",
            timeout_s: float = 30.0, allow_risk: bool = False,
            permission: str = "workspace-write") -> dict:
    from dgtf_super_agent.src import executor_port
    ok, why, argv = executor_port.resolve_cmd({"cmd": command})
    mode = str(mode or "auto").lower()
    if mode == "sandbox" or (mode == "auto" and not ok):
        from dgtf_engine.sa.arch.dsec_sandbox import run as _sandbox
        out = _sandbox(command, root=root, timeout_s=timeout_s,
                       input_text=stdin, allow_risk=allow_risk)
        out["mode"] = "sandbox"
        return out
    if not ok:
        return {"ok": False, "mode": "whitelist", "error": why,
                "command": command}
    if not execute_it:
        return {"ok": True, "mode": "whitelist", "dry_run": True,
                "command": command, "argv": argv}
    detail = {}
    ok2, note = executor_port.apply_action(
        Path(root), {"op": "run_cmd", "cmd": command}, detail=detail,
        permission=permission)
    return {"ok": bool(ok2), "mode": "whitelist", "executed": True,
            "command": command, "argv": argv, "note": note,
            "detail": detail}
