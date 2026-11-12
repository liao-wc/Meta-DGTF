# -*- coding: utf-8 -*-
"""Super Agent orchestration architecture (pure policy/plan/state helpers).

The executable queue lives in App/server; this module owns the architecture
contract so the UI and tests can share one definition:

    治理决策 -> 子会话并行执行 -> 统一输出 -> 学习回写 -> 恢复主会话
"""
from __future__ import annotations

import time

SCHEMA = "meta_dgtf.super_agent.orchestration.v1"

POLICY = {
    "mode": "parallel",
    "max_children": 3,
    "child_timeout_s": 120,
    "max_retries": 2,
    "restore_main": True,
    "executor": "dsh-multi-child-session",
    "backends": ["dgtf_super_agent", "local"],
    "roles": ["引擎", "治理", "App", "DSH", "学习"],
}


def policy():
    return dict(POLICY)


def architecture():
    """Stable architecture contract shared by backend and App."""
    return {
        "schema": SCHEMA,
        "pipeline": ["治理决策", "子会话并行执行", "收集结果",
                     "统一输出", "学习回写", "恢复主会话"],
        "roles": list(POLICY["roles"]),
        "policy": policy(),
        "backends": list(POLICY["backends"]),
    }


def plan(task, children):
    """Build a deterministic execution plan for a delegated task."""
    text = str(task or "").strip()
    rows = []
    for child in list(children or [])[:POLICY["max_children"]]:
        if isinstance(child, str):
            sid, name = "", child
        else:
            sid = str((child or {}).get("session_id") or "")
            name = str((child or {}).get("name") or "")
        rows.append({"name": name, "session_id": sid,
                     "status": "queued"})
    return {
        "schema": SCHEMA,
        "task": text,
        "policy": policy(),
        "parallel": True,
        "children": rows,
        "steps": ["govern", "dispatch_parallel", "collect", "unify",
                  "learn", "restore_main"],
        "created_at": time.time(),
    }


def state_snapshot(pending=0, dispatch_active=False, children=None,
                   latest=None, queue=None, current_session_id="",
                   main_session_id="", live=None, dsh=None):
    """Build the stable state view consumed by App."""
    p = int(pending or 0)
    return {
        "schema": SCHEMA,
        "state": "running" if p else (
            "done" if (latest or {}).get("acceptance") else "idle"),
        "dispatch_active": bool(dispatch_active),
        "pending": p,
        "policy": policy(),
        "children": list(children or []),
        "latest": dict(latest or {}),
        "queue": list(queue or []),
        "current_session_id": str(current_session_id or ""),
        "main_session_id": str(main_session_id or ""),
        "live": list(live or []),
        "dsh": dict(dsh or {}),
    }
