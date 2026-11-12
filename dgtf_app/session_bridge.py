# -*- coding: utf-8 -*-
"""Local Super Agent <-> DSH execution session bindings.

One local Super Agent session is the user-facing conversation of record; its
bound DSH session is the execution backend. Bindings are stored separately so
the existing local history format stays unchanged.
"""
from __future__ import annotations

import json
import os
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PATH = ROOT / "dgtf_memory" / "agent_console" / "session_bindings.json"
_LOCK = threading.Lock()


def _read():
    try:
        data = json.loads(PATH.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:  # noqa: BLE001
        return {}


def _write(data):
    PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp = PATH.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    os.replace(tmp, PATH)


def get(local_session_id):
    sid = str(local_session_id or "").strip()
    if not sid:
        return None
    with _LOCK:
        rec = _read().get(sid)
    return dict(rec) if isinstance(rec, dict) else None


def bind(local_session_id, dsh_session_id, mode="dedicated"):
    local_sid = str(local_session_id or "").strip()
    dsh_sid = str(dsh_session_id or "").strip()
    if not local_sid or not dsh_sid:
        raise ValueError("local_session_id_and_dsh_session_id_required")
    rec = {"local_session_id": local_sid,
           "dsh_session_id": dsh_sid,
           "mode": str(mode or "dedicated"),
           "updated_at": time.time()}
    with _LOCK:
        data = _read()
        old = data.get(local_sid) or {}
        rec["created_at"] = float(old.get("created_at") or time.time())
        rec["last_seq"] = int(old.get("last_seq") or 0)
        data[local_sid] = rec
        _write(data)
    return dict(rec)


def update_seq(local_session_id, seq):
    sid = str(local_session_id or "").strip()
    if not sid:
        return
    with _LOCK:
        data = _read()
        rec = data.get(sid)
        if not isinstance(rec, dict):
            return
        rec["last_seq"] = int(seq or 0)
        rec["updated_at"] = time.time()
        data[sid] = rec
        _write(data)


def unbind(local_session_id):
    sid = str(local_session_id or "").strip()
    if not sid:
        return False
    with _LOCK:
        data = _read()
        existed = sid in data
        data.pop(sid, None)
        _write(data)
    return existed


def list_bindings():
    with _LOCK:
        data = _read()
    return [dict(v) for v in data.values() if isinstance(v, dict)]
