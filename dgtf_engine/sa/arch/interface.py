# -*- coding: utf-8 -*-
"""L2 交互层：请求归一化与响应投影。

只做纯转换，不碰网络/文件；App/CLI 仍负责真正的 HTTP/CLI。
"""
from __future__ import annotations

from dgtf_engine.sa.arch import contracts


def accept(task, ctx=None, run_id="", root=None) -> dict:
    c = dict(ctx or {})
    text = str(task or "").strip()
    return {
        "task": text,
        "ctx": c,
        "run_id": contracts.sanitize_run_id(run_id or c.get("run_id")
                                            or contracts.new_run_id()),
        "root": str(root or contracts.default_root()),
        "mode": str(c.get("mode") or "auto"),
        "session_id": str(c.get("session_id")
                          or c.get("local_session_id") or "current"),
        "permission": str(c.get("permission") or "workspace-write"),
        "budget_mode": str(c.get("budget_mode") or "balanced"),
        "dry_run": bool(c.get("dry_run")),
        "images": list(c.get("images") or []),
        "attachments": list(c.get("attachments") or []),
        "history": list(c.get("history") or []),
        "created_at": __import__("time").time(),
    }


def respond(arch: dict) -> dict:
    """把 ArchRun 投影成 App 现有 dispatch 结果（增量加 arch）。"""
    from dgtf_engine.sa.arch import view
    return view.to_dispatch_result(arch)
