"""One-call Super Agent system status for autonomous self-inspection."""
from __future__ import annotations

from pathlib import Path


def _safe(fn, default=None):
    try:
        return fn()
    except Exception:
        return default


def status(root="."):
    root = Path(root)
    out = {"ok": True, "version": "", "capabilities": [], "dsh": {},
           "dgtf": {}, "queue": {}, "feedback": {}, "local_model": False,
           "runstore": {}}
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
        "layers_11", "backend_chain", "agent_loop", "kernel_engine",
        "team_engine", "dsh_current", "dsh_task", "dsh_status",
        "dsh_cancel", "runstore", "audit", "kernel",
    ]
    try:
        from dgtf_engine.sa.dsh_client import status as _dsh_status
        out["dsh"] = _dsh_status()
    except Exception as exc:  # noqa: BLE001
        out["dsh"] = {"ok": False, "error": str(exc)}
    try:
        from dgtf_engine.sa.arch import kernel as _kern
        out["dgtf"] = _kern.status(root)
    except Exception as exc:  # noqa: BLE001
        out["dgtf"] = {"ok": False, "error": str(exc)}
    try:
        from dgtf_app import engine_runner as _er
        _tasks = _er.list_tasks()
        out["queue"] = {
            "engine_runner": True,
            "queued": sum(1 for t in _tasks if t.get("status") == "queued"),
            "running": sum(1 for t in _tasks if t.get("status") == "running"),
            "done": sum(1 for t in _tasks if t.get("status") == "done"),
            "total": len(_tasks),
        }
    except Exception as exc:  # noqa: BLE001
        out["queue"] = {"error": str(exc)}
    try:
        from dgtf_engine.sa.feedback import FeedbackStore
        out["feedback"] = FeedbackStore(root).stats()
    except Exception as exc:  # noqa: BLE001
        out["feedback"] = {"error": str(exc)}
    try:
        from dgtf_engine.sa.arch import runstore as _store
        out["runstore"] = _store.stats(root)
    except Exception as exc:  # noqa: BLE001
        out["runstore"] = {"error": str(exc)}
    try:
        from dgtf_engine.sa.autonomy_driver import probe_local_model
        out["local_model"] = bool(probe_local_model())
    except Exception:
        pass
    return out
