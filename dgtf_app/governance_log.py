# -*- coding: utf-8 -*-
"""治理层审计日志：记录每次 governed 发送的治理元数据，不记录完整 prompt。"""
from __future__ import annotations

import json
import re
import time
from pathlib import Path


def default_path(root=None):
    return Path(root or Path(__file__).resolve().parent.parent) / "dgtf_memory" / "governance" / "governance_log.jsonl"


def _safe(text, limit=240):
    s = str(text or "")
    s = re.sub(r"(?i)(bearer\s+)[A-Za-z0-9._\-]+", r"\1***", s)
    s = re.sub(r"sk-[A-Za-z0-9]{8,}", "sk-***", s)
    s = re.sub(r"(?i)(api[_-]?key|token|secret|password)\s*[:=]\s*\S+",
               r"\1=***", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s[:limit]


def record(session_id="", task="", meta=None, dry_run=False, path=None):
    meta = dict(meta or {})
    row = {
        "ts": int(time.time()),
        "session_id": str(session_id or ""),
        "goal": str(meta.get("governance") or ""),
        "route": str(meta.get("route") or ""),
        "memory_hits": int(meta.get("memory_hits") or 0),
        "prompt_chars": int(meta.get("prompt_chars") or 0),
        "budget": meta.get("budget") or {},
        "dry_run": bool(dry_run),
        "task": _safe(task),
    }
    try:
        p = Path(path or default_path())
        p.parent.mkdir(parents=True, exist_ok=True)
        with p.open("a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    except Exception:
        pass
    return row


def recent(limit=20, session_id="", path=None):
    limit = max(1, min(200, int(limit or 20)))
    rows = []
    try:
        p = Path(path or default_path())
        if not p.is_file():
            return []
        for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                row = json.loads(line)
            except Exception:
                continue
            if not isinstance(row, dict):
                continue
            if session_id and str(row.get("session_id") or "") != str(session_id):
                continue
            rows.append(row)
    except Exception:
        return []
    return rows[-limit:][::-1]


def last(session_id="", path=None):
    rows = recent(limit=1, session_id=session_id, path=path)
    return rows[0] if rows else None
