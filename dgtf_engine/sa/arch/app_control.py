# -*- coding: utf-8 -*-
"""SA 对 App 的确定性控制入口：导航/刷新/目标控制 + 白名单命令执行。

设计：
  · App 导航不经过 LLM，deterministic preflight；
  · 命令只允许 executor_port.CMD_RULES 白名单（只读/验证类），不开放 shell；
  · 返回结构化 action/result，App 前端据此执行 openSheet/refresh。
"""
from __future__ import annotations

import re
from pathlib import Path

from dgtf_engine.sa.arch import preflight


def _command_text(task: str) -> str:
    t = str(task or "").strip()
    m = re.match(r"^(?:执行命令|运行命令|运行|执行)[：:\s]+(.+)$", t)
    return m.group(1).strip() if m else ""


def control(task: str, *, root=".", execute_command: bool = False) -> dict:
    task = str(task or "").strip()
    if not task:
        return {"ok": False, "error": "task_required"}
    try:
        act = preflight.app_action(task)
    except Exception:
        act = None
    if act:
        return {"ok": True, "kind": "app_action", "action": act,
                "label": act.get("label") or "", "executed": False}
    cmd = _command_text(task)
    if not cmd:
        return {"ok": False, "error": "not_app_control_or_command",
                "hint": "示例：打开 Super Agent 面板 / 刷新 App / 执行命令: python --version"}
    from dgtf_super_agent.src import executor_port as ep
    ok, why, argv = ep.resolve_cmd({"cmd": cmd})
    if not ok:
        return {"ok": False, "kind": "command", "error": why,
                "command": cmd, "executed": False}
    detail = {}
    if execute_command:
        ok2, note = ep.apply_action(Path(root), {"op": "run_cmd", "cmd": cmd},
                                    detail=detail)
        return {"ok": bool(ok2), "kind": "command", "command": cmd,
                "argv": argv, "executed": True, "note": note,
                "detail": detail}
    return {"ok": True, "kind": "command", "command": cmd, "argv": argv,
            "executed": False, "dry_run": True}
