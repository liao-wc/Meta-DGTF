"""One-call Super Agent system status for autonomous self-inspection."""
from __future__ import annotations

import json
from pathlib import Path


def _safe(fn, default=None):
    try:
        return fn()
    except Exception:
        return default


def status(root="."):
    root = Path(root)
    out = {"ok": True, "version": "", "capabilities": [], "dsh": {},
           "dgtf": {}, "queue": {}, "feedback": {}, "local_model": False}
    try:
        p = root / "dgtf_app" / "server.py"
        if p.is_file():
            for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
                if line.startswith("APP_VERSION"):
                    out["version"] = line.split("=", 1)[1].strip().strip('"')
                    break
    except Exception:
        pass
    out["capabilities"] = [
        "direct", "workspace", "answer_local", "answer_remote",
        "advanced", "agent_loop", "production", "dsh_current",
        "dsh_task", "dsh_status", "dsh_cancel",
        "dgtf_status", "dgtf_artifact", "queue",
    ]
    try:
        from .dsh_client import status as _dsh_status
        out["dsh"] = _dsh_status()
    except Exception as exc:
        out["dsh"] = {"ok": False, "error": str(exc)}
    try:
        from .dgtf_tools import status as _dgtf_status
        out["dgtf"] = _dgtf_status(root)
    except Exception as exc:
        out["dgtf"] = {"ok": False, "error": str(exc)}
    try:
        from .task_queue import TaskQueue
        q = TaskQueue(root / "dgtf_memory" / "super_agent_queue.json")
        out["queue"] = q.stats()
    except Exception as exc:
        out["queue"] = {"error": str(exc)}
    try:
        from .feedback import FeedbackStore
        out["feedback"] = FeedbackStore(root).stats()
    except Exception as exc:
        out["feedback"] = {"error": str(exc)}
    try:
        from .autonomy import local_model_available
        out["local_model"] = local_model_available()
    except Exception:
        pass
    return out
