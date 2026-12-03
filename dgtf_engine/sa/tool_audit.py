# -*- coding: utf-8 -*-
"""Append-only audit log for SA local tool actions (reproducible evidence)."""
from __future__ import annotations
import json
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LOG = ROOT / "dgtf_memory" / "audit" / "tool_actions.jsonl"
_LOCK = threading.Lock()


def append(local_sid: str, task: str, result: dict) -> None:
    r = result or {}
    row = {
        "ts": time.time(),
        "iso": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "local_session_id": str(local_sid or "")[:120],
        "task": str(task or "")[:300],
        "ok": bool(r.get("ok")),
        "backend": str(r.get("backend") or "")[:60],
        "detail": str(r.get("detail") or "")[:80],
        "path": str(r.get("path") or "")[:300],
        "backup": str(r.get("backup") or "")[:300],
        "error": str(r.get("error") or "")[:300],
        "command": str(r.get("command") or "")[:300],
    }
    try:
        with _LOCK:
            LOG.parent.mkdir(parents=True, exist_ok=True)
            with LOG.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    except Exception:  # noqa: BLE001
        pass


def recent(limit: int = 50) -> list:
    rows = []
    try:
        lines = LOG.read_text(encoding="utf-8", errors="replace").splitlines()
        for line in lines[-max(1, int(limit or 50)):]:
            try:
                rows.append(json.loads(line))
            except Exception:
                continue
    except Exception:
        pass
    return rows
