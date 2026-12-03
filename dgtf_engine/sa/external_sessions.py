# -*- coding: utf-8 -*-
"""SA ownership registry for external DSH sessions.

External DSH GUI / bridge sessions are no longer treated as independent
owners: every discovered session is adopted into this registry as SA-managed.
The registry is the single source of truth for ownership; DSH remains an
executor that SA can dispatch to.
"""
from __future__ import annotations

import json
import os
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REGISTRY_PATH = ROOT / "dgtf_memory" / "sa_external_sessions.json"
_LOCK = threading.RLock()
MAX_ROWS = 1000


def _load() -> dict:
    try:
        d = json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))
        if isinstance(d, dict):
            d.setdefault("schema", "meta_dgtf.sa_external_sessions.v1")
            d.setdefault("sessions", {})
            return d
    except Exception:  # noqa: BLE001
        pass
    return {"schema": "meta_dgtf.sa_external_sessions.v1",
            "owner": "SA", "policy": "all_external_sessions_managed_by_sa",
            "sessions": {}}


def _save(d: dict) -> None:
    REGISTRY_PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp = REGISTRY_PATH.with_suffix(".tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    os.replace(str(tmp), str(REGISTRY_PATH))


def adopt(session_id, title="", source="dsh", conversation_id="") -> dict:
    """Idempotently register one external session as SA-managed."""
    sid = str(session_id or "").strip()
    if not sid:
        return {}
    now = time.time()
    with _LOCK:
        d = _load()
        rows = d.setdefault("sessions", {})
        cur = rows.get(sid) or {}
        _title = str(title or cur.get("title") or "")
        _cid = str(conversation_id or cur.get("conversation_id") or "")
        entry = dict(cur) if cur else {
            "id": sid, "owner": "SA", "managed_by": "sa",
            "source": str(source or "dsh"),
            "adopted_at": now, "last_seen": now,
        }
        changed = not cur
        if _title and entry.get("title") != _title:
            entry["title"] = _title; changed = True
        if _cid and entry.get("conversation_id") != _cid:
            entry["conversation_id"] = _cid; changed = True
        if not changed:
            return dict(entry)
        entry["owner"] = "SA"
        entry["managed_by"] = "sa"
        entry["last_seen"] = now
        rows[sid] = entry
        if len(rows) > MAX_ROWS:
            for k in sorted(rows, key=lambda x: float(rows[x].get("last_seen") or 0))[:-MAX_ROWS]:
                rows.pop(k, None)
        d["owner"] = "SA"
        d["policy"] = "all_external_sessions_managed_by_sa"
        d["updated_at"] = now
        _save(d)
        return dict(entry)


def adopt_rows(rows) -> list:
    """Adopt every row and annotate it with SA ownership fields."""
    out = []
    for row in rows or []:
        if not isinstance(row, dict):
            continue
        sid = row.get("session_id") or row.get("id") or ""
        cid = row.get("id") or ""
        title = row.get("title") or row.get("last_task") or ""
        ent = adopt(sid, title=title, source="dsh", conversation_id=cid)
        r = dict(row)
        r["owner"] = "SA"
        r["managed_by"] = "sa"
        r["sa_managed"] = True
        if ent:
            r["sa_adopted_at"] = ent.get("adopted_at")
        out.append(r)
    return out


def list_registry(limit: int = 300) -> list:
    with _LOCK:
        d = _load()
        rows = list((d.get("sessions") or {}).values())
    rows.sort(key=lambda x: float(x.get("last_seen") or 0), reverse=True)
    return rows[:max(1, int(limit or 300))]


def status() -> dict:
    with _LOCK:
        d = _load()
        rows = d.get("sessions") or {}
    running = [x for x in rows.values() if x.get("running")]
    return {"ok": True, "owner": "SA", "managed_by": "sa",
            "policy": d.get("policy"),
            "sessions": len(rows), "running": len(running),
            "registry": str(REGISTRY_PATH),
            "updated_at": d.get("updated_at")}
