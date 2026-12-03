# -*- coding: utf-8 -*-
"""Persistent SA <-> user message inbox for the Self panel.

Messages are append-only JSONL. The user can send a message, SA can push a
proactive message, and the UI polls the same source.
"""
from __future__ import annotations

import json
import threading
import time
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PATH = ROOT / "dgtf_memory" / "self" / "messages.jsonl"
_LOCK = threading.RLock()
MAX_ROWS = 2000


def _load() -> list:
    rows = []
    try:
        if PATH.is_file():
            for line in PATH.read_text(encoding="utf-8", errors="replace").splitlines()[-MAX_ROWS:]:
                try:
                    rows.append(json.loads(line))
                except Exception:
                    pass
    except Exception:
        pass
    return rows


def append(role: str, text: str, kind: str = "", refs=None) -> dict:
    text = str(text or "").strip()
    if not text:
        return {"ok": False, "error": "text_required"}
    role = "sa" if str(role).lower() in ("sa", "assistant", "agent") else "user"
    with _LOCK:
        rows = _load()
        seq = int(rows[-1].get("seq") or 0) + 1 if rows else 1
        rec = {"seq": seq, "id": "msg-" + uuid.uuid4().hex[:12],
               "role": role, "text": text[:8000], "kind": str(kind or "")[:80],
               "refs": [str(x)[:300] for x in (refs or [])][:10],
               "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
               "epoch": time.time()}
        PATH.parent.mkdir(parents=True, exist_ok=True)
        with PATH.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec, ensure_ascii=False) + chr(10))
        return {"ok": True, "message": rec}


def listing(after_seq: int = 0, limit: int = 50) -> dict:
    rows = [r for r in _load() if int(r.get("seq") or 0) > int(after_seq or 0)]
    rows = rows[-max(1, min(200, int(limit or 50))):]
    return {"ok": True, "messages": rows, "path": str(PATH),
            "last_seq": int(rows[-1].get("seq") or 0) if rows else int(after_seq or 0)}


def push_sa(text: str, kind: str = "proactive", refs=None) -> dict:
    return append("sa", text, kind=kind, refs=refs)


__all__ = ["append", "listing", "push_sa", "PATH"]
