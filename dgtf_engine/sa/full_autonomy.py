# -*- coding: utf-8 -*-
"""Full-autonomy takeover: all capabilities, model selects tools.

This is an explicit, opt-in mode. The mission row carries autonomy=full,
workspace-write permission, web/tools open; the worker passes it into the
11-layer pipeline. It does not weaken ordinary chat/tool safety for callers
that do not opt in.
"""
from __future__ import annotations

from pathlib import Path

from dgtf_engine.sa import mission

FULL_CONFIG = {
    "source": "full_autonomy",
    "autonomy": "full",
    "allow_web": True,
    "allowed_tools": ["*"],
    "native_tools": True,
    "orchestration": "off",
    "executor": "agent_loop",
    "adaptive_retry": True,
    "full_access": True,
    "max_steps": 8,
    "max_tool_steps": 8,
    "task_timeout_s": 900,
    "max_tokens": 60000,
}


def start_takeover(goal: str, project_root=None, max_wall: float = 1800,
                   max_attempts: int = 2, priority: int = 20,
                   start_worker: bool = True) -> dict:
    root = Path(project_root or Path(__file__).resolve().parents[2])
    text = str(goal or "").strip() or (
        "完全接管本项目：先审计当前工程状态与风险，再按优先级自主修复，"
        "所有读写/执行/联网能力开放，模型自选工具；每步留下可审计记录。")
    cfg = dict(FULL_CONFIG)
    row = mission.create(root, text, max_attempts=max_attempts,
                         permission="workspace-write",
                         max_wall=float(max_wall or 1800),
                         config=cfg, priority=int(priority or 0))
    if start_worker:
        try:
            from dgtf_app.agent_console import ensure_mission_worker
            ensure_mission_worker(0)
        except Exception:
            pass
    return row


def status(project_root=None, limit: int = 30) -> dict:
    root = Path(project_root or Path(__file__).resolve().parents[2])
    rows = [m for m in mission.list_missions(root, limit)
            if str((m.get("config") or {}).get("source") or "")
            == "full_autonomy"]
    return {"total": len(rows), "missions": rows}
