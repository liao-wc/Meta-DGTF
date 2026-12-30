# -*- coding: utf-8 -*-
"""Daily resource budgets for self-learning/self-iteration/dependency work."""
from __future__ import annotations

import json
import time
import threading
import uuid
from pathlib import Path

from dgtf_engine.sa.file_lock import exclusive

ROOT = Path(__file__).resolve().parents[2]
_LOCK = threading.RLock()
DEFAULTS = {
    "self_iterations": 20,
    "deps_installs": 8,
    "tokens": 2_000_000,
    "wall_seconds": 7200,
}


def _path(root=None):
    base = Path(root or ROOT) / "dgtf_memory" / "self"
    base.mkdir(parents=True, exist_ok=True)
    return base / "budget.json"


def _today():
    return time.strftime("%Y-%m-%d")


def _blank():
    return {"schema": "meta_dgtf.self.budget.v1", "date": _today(),
            "used": {k: 0 for k in DEFAULTS}, "limits": dict(DEFAULTS),
            "updated": time.strftime("%Y-%m-%dT%H:%M:%S")}


def load(root=None):
    p = _path(root)
    with exclusive(p, timeout=8.0):
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
            if not isinstance(d, dict):
                raise ValueError("bad")
        except Exception:
            d = _blank()
    if d.get("date") != _today():
        d = _blank()
    d.setdefault("used", {})
    d.setdefault("limits", {})
    for k, v in DEFAULTS.items():
        d["used"].setdefault(k, 0)
        d["limits"].setdefault(k, v)
    return d


def save(d, root=None):
    with _LOCK:
        p = _path(root)
        with exclusive(p):
            d["updated"] = time.strftime("%Y-%m-%dT%H:%M:%S")
            # ★ [SA V0.16.23] 唯一临时文件（固定 .tmp 并发会互相踩）。
            tmp = p.with_name(p.name + ".tmp-" + uuid.uuid4().hex[:8])
            tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1),
                           encoding="utf-8")
            tmp.replace(p)
            return d


def status(root=None):
    d = load(root)
    return {"ok": True, "date": d["date"], "used": d["used"],
            "limits": d["limits"],
            "remaining": {k: max(0, float(d["limits"].get(k, 0)) - float(d["used"].get(k, 0)))
                          for k in DEFAULTS},
            "path": str(_path(root))}


def check(kind, amount=1, root=None):
    d = load(root)
    limit = float(d["limits"].get(kind) or 0)
    used = float(d["used"].get(kind) or 0)
    amount = float(amount or 1)
    return {"ok": used + amount <= limit, "kind": kind,
            "used": used, "amount": amount, "limit": limit,
            "remaining": max(0.0, limit - used)}


def consume(kind, amount=1, root=None):
    with _LOCK:
        with exclusive(_path(root)):
            d = load(root)
            limit = float(d["limits"].get(kind) or 0)
            used = float(d["used"].get(kind) or 0)
            amount = float(amount or 1)
            if used + amount > limit:
                return {"ok": False, "error": "budget_exceeded", "kind": kind,
                        "used": used, "amount": amount, "limit": limit}
            d["used"][kind] = used + amount
            save(d, root)
            return {"ok": True, "kind": kind, "used": d["used"][kind],
                    "limit": limit,
                    "remaining": max(0.0, limit - d["used"][kind])}


__all__ = ["load", "save", "status", "check", "consume", "DEFAULTS"]
