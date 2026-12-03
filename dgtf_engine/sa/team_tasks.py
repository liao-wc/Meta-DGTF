# -*- coding: utf-8 -*-
"""DSH agent-team task DAG 的 SA 适配：共享任务板 + CAS 认领。

不复制 DSH 的调度器；先提供可持久化、可审计的任务 DAG：
- create/list/claim/complete/block
- blocked_by 依赖：被阻塞任务不可 claim
- CAS revision：陈旧认领/完成被拒绝
- owner 标识调用者
"""
from __future__ import annotations

import json
import os
import threading
import time
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REL = Path("dgtf_memory") / "agent_console" / "team_tasks.json"
MAX_TASKS = 256
STATUSES = ("pending", "claimed", "done", "blocked")
_LOCK = threading.RLock()


def _path(root=None) -> Path:
    return Path(root or ROOT) / REL


def _load(root) -> dict:
    try:
        obj = json.loads(_path(root).read_text(encoding="utf-8"))
        if isinstance(obj, dict):
            obj.setdefault("tasks", [])
            return obj
    except Exception:
        pass
    return {"schema": "meta_dgtf.sa_team_tasks.v1", "tasks": []}


def _save(root, obj) -> None:
    p = _path(root)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(p.name + ".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    os.replace(str(tmp), str(p))


def _find(obj, task_id) -> dict:
    for x in obj.get("tasks") or []:
        if str(x.get("id")) == str(task_id):
            return x
    return {}


def create(root, title, owner="", blocked_by=None, parent="") -> dict:
    title = str(title or "").strip()
    if not title:
        return {}
    obj = _load(root)
    if len(obj.get("tasks") or []) >= MAX_TASKS:
        return {}
    t = {"id": "task-" + uuid.uuid4().hex[:10],
         "title": title[:500], "owner": str(owner or "")[:120],
         "parent": str(parent or "")[:80],
         "status": "pending", "revision": 1,
         "blocked_by": [str(x)[:80] for x in (blocked_by or [])][:16],
         "created": time.time(), "updated": time.time(),
         "claimed_at": 0.0, "finished_at": 0.0,
         "result": "", "error": ""}
    obj["tasks"].append(t)
    _save(root, obj)
    return dict(t)


def ls(root, status="", limit=50) -> dict:
    obj = _load(root)
    rows = [dict(x) for x in obj.get("tasks") or []]
    st = str(status or "").strip()
    if st:
        rows = [x for x in rows if str(x.get("status")) == st]
    rows.sort(key=lambda x: float(x.get("created") or 0))
    cap = max(1, min(200, int(limit or 50)))
    return {"ok": True, "tasks": rows[:cap], "count": min(len(rows), cap),
            "total": len(rows)}


def ready(root, owner="") -> list:
    obj = _load(root)
    done = {str(x.get("id")) for x in obj.get("tasks") or []
            if x.get("status") == "done"}
    out = []
    for x in obj.get("tasks") or []:
        if x.get("status") != "pending":
            continue
        if any(str(d) not in done for d in (x.get("blocked_by") or [])):
            continue
        if owner and x.get("owner") and str(x.get("owner")) != str(owner):
            continue
        out.append(dict(x))
    return out


def claim(root, task_id, owner, expected_revision=None) -> dict:
    with _LOCK:
        obj = _load(root)
        t = _find(obj, task_id)
        if not t:
            return {"ok": False, "error": "task_not_found"}
        if t.get("status") != "pending":
            return {"ok": False, "error": "task_not_pending", "task": t}
        if expected_revision is not None and int(t.get("revision") or 0) != int(expected_revision):
            return {"ok": False, "error": "stale_revision", "task": t}
        done = {str(x.get("id")) for x in obj.get("tasks") or []
                if x.get("status") == "done"}
        missing = [d for d in (t.get("blocked_by") or []) if str(d) not in done]
        if missing:
            return {"ok": False, "error": "blocked", "missing": missing, "task": t}
        t["status"] = "claimed"
        t["owner"] = str(owner or "")[:120]
        t["claimed_at"] = time.time()
        t["updated"] = time.time()
        t["revision"] = int(t.get("revision") or 0) + 1
        _save(root, obj)
        return {"ok": True, "task": dict(t)}


def complete(root, task_id, owner, result="", expected_revision=None) -> dict:
    obj = _load(root)
    t = _find(obj, task_id)
    if not t:
        return {"ok": False, "error": "task_not_found"}
    if t.get("status") != "claimed":
        return {"ok": False, "error": "task_not_claimed", "task": t}
    if owner and t.get("owner") and str(t.get("owner")) != str(owner):
        return {"ok": False, "error": "not_owner", "task": t}
    if expected_revision is not None and int(t.get("revision") or 0) != int(expected_revision):
        return {"ok": False, "error": "stale_revision", "task": t}
    t["status"] = "done"
    t["result"] = str(result or "")[:4000]
    t["finished_at"] = time.time()
    t["updated"] = time.time()
    t["revision"] = int(t.get("revision") or 0) + 1
    _save(root, obj)
    return {"ok": True, "task": dict(t)}


def block(root, task_id, owner, error="", expected_revision=None) -> dict:
    obj = _load(root)
    t = _find(obj, task_id)
    if not t:
        return {"ok": False, "error": "task_not_found"}
    if owner and t.get("owner") and str(t.get("owner")) != str(owner):
        return {"ok": False, "error": "not_owner", "task": t}
    if expected_revision is not None and int(t.get("revision") or 0) != int(expected_revision):
        return {"ok": False, "error": "stale_revision", "task": t}
    t["status"] = "blocked"
    t["error"] = str(error or "")[:1000]
    t["updated"] = time.time()
    t["revision"] = int(t.get("revision") or 0) + 1
    _save(root, obj)
    return {"ok": True, "task": dict(t)}

def reap_stale(root=None, max_age_s: float = 1800.0) -> dict:
    """Mark stale pending/claimed tasks blocked so they stop poisoning health.

    Completed tasks are kept as audit history. Reaped tasks keep error evidence
    instead of being deleted.
    """
    now = time.time()
    limit = max(60.0, float(max_age_s or 1800.0))
    reaped = []
    with _LOCK:
        obj = _load(root)
        for t in obj.get("tasks") or []:
            st = str(t.get("status") or "")
            if st not in ("pending", "claimed"):
                continue
            ts = float(t.get("updated") or t.get("created") or 0)
            if ts and now - ts <= limit:
                continue
            t["status"] = "blocked"
            t["error"] = "stale_reaped: no progress > %ss" % int(limit)
            t["updated"] = now
            t["revision"] = int(t.get("revision") or 0) + 1
            reaped.append({"id": t.get("id"), "title": t.get("title"),
                           "owner": t.get("owner"), "age_s": round(now - ts, 1)})
        if reaped:
            _save(root, obj)
    return {"ok": True, "reaped": len(reaped), "items": reaped[:20]}
