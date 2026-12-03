# -*- coding: utf-8 -*-
"""DSH jobs registry 的 SA 适配：统一记录 shell / workflow / agent 等后台任务。

只做持久登记与状态查询，不持有进程句柄；实际执行仍由各执行器负责。
"""
from __future__ import annotations

import json
import os
import threading
import time
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REL = Path("dgtf_memory") / "agent_console" / "jobs.json"
MAX_JOBS = 200
_LOCK = threading.RLock()


def _path(root=None) -> Path:
    return Path(root or ROOT) / REL


def _load(root) -> dict:
    try:
        obj = json.loads(_path(root).read_text(encoding="utf-8"))
        if isinstance(obj, dict):
            obj.setdefault("jobs", [])
            return obj
    except Exception:
        pass
    return {"schema": "meta_dgtf.sa_jobs.v1", "jobs": []}


def _save(root, obj) -> None:
    p = _path(root)
    p.parent.mkdir(parents=True, exist_ok=True)
    jobs = list(obj.get("jobs") or [])
    if len(jobs) > MAX_JOBS:
        terminal = [j for j in jobs if j.get("status") not in ("running", "pending")]
        live = [j for j in jobs if j.get("status") in ("running", "pending")]
        terminal.sort(key=lambda j: float(j.get("updated_at") or 0))
        keep = (terminal[-(MAX_JOBS - len(live)):] if len(live) <= MAX_JOBS
                else live[-MAX_JOBS:]) + live
        obj["jobs"] = keep[-MAX_JOBS:]
    tmp = p.with_name(p.name + ".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    os.replace(str(tmp), str(p))


def create(root=None, kind="job", owner="", title="", job_id="", meta=None) -> dict:
    with _LOCK:
        obj = _load(root)
        jid = str(job_id or ("job-" + uuid.uuid4().hex[:10]))
        if any(str(j.get("id")) == jid for j in obj.get("jobs") or []):
            return _find(obj, jid)
        now = time.time()
        row = {"id": jid, "kind": str(kind or "job")[:40],
               "owner": str(owner or "")[:120],
               "title": str(title or "")[:500],
               "status": "running", "meta": dict(meta or {}),
               "result": "", "error": "",
               "created_at": now, "updated_at": now, "finished_at": 0.0}
        obj.setdefault("jobs", []).append(row)
        _save(root, obj)
        return dict(row)


def _find(obj, job_id) -> dict:
    for j in obj.get("jobs") or []:
        if str(j.get("id")) == str(job_id):
            return dict(j)
    return {}


def update(root=None, job_id="", status="", result="", error="",
           meta=None) -> dict:
    with _LOCK:
        obj = _load(root)
        for j in obj.get("jobs") or []:
            if str(j.get("id")) != str(job_id):
                continue
            if status:
                j["status"] = str(status)[:40]
            if result:
                j["result"] = str(result)[:4000]
            if error:
                j["error"] = str(error)[:1000]
            if meta:
                j["meta"] = dict(meta)
            j["updated_at"] = time.time()
            if j.get("status") not in ("running", "pending"):
                j["finished_at"] = time.time()
            _save(root, obj)
            return dict(j)
        return {}


def get(root=None, job_id="") -> dict:
    with _LOCK:
        return _find(_load(root), job_id)


def list_jobs(root=None, limit=50, status="", owner="") -> dict:
    with _LOCK:
        rows = [dict(j) for j in _load(root).get("jobs") or []]
    st = str(status or "").strip()
    if st:
        rows = [j for j in rows if str(j.get("status")) == st]
    ow = str(owner or "").strip()
    if ow:
        rows = [j for j in rows if str(j.get("owner")) == ow]
    rows.sort(key=lambda j: float(j.get("updated_at") or 0), reverse=True)
    cap = max(1, min(200, int(limit or 50)))
    return {"ok": True, "jobs": rows[:cap], "count": min(len(rows), cap),
            "total": len(rows)}


def cancel(root=None, job_id="", reason="user") -> dict:
    j = update(root, job_id, "cancelled", error=str(reason or "cancelled"))
    return {"ok": bool(j), "job": j}
