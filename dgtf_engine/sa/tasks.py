# -*- coding: utf-8 -*-
"""SA deep 任务桥：统一走 Meta-DGTF engine_runner 队列 + outputs_index。

目的：SA 不再自己维护一套“深任务运行记录/产物目录”。
- 提交：engine_runner.start_task
- 轮询：engine_runner.get_task
- 产物：outputs_index.scan + 任务 output_name
- 归属：engine_runner 写的 .sa_link.json（session_id/task_id）
"""
from __future__ import annotations

import json
import time
from pathlib import Path


def _runner():
    from dgtf_app import engine_runner as er
    return er


def _outputs():
    from dgtf_app import outputs_index as oi
    return oi


def available() -> bool:
    try:
        return bool(_runner().find_engine().is_file())
    except Exception:
        return False


def submit(task: str, opts: dict | None = None, session_id: str = "",
           mock: bool = False) -> dict:
    er = _runner()
    o = dict(opts or {})
    if session_id:
        o["session_id"] = str(session_id)
    if mock:
        o["mock"] = True
    tid = er.start_task(str(task or ""), o)
    return {"ok": True, "task_id": str(tid), "session_id": str(session_id),
            "mock": bool(mock)}


def get(task_id: str) -> dict:
    try:
        return dict(_runner().get_task(str(task_id)) or {})
    except Exception:
        return {}


def list_tasks(limit: int = 10) -> list:
    try:
        return list(_runner().list_tasks() or [])[:max(1, int(limit))]
    except Exception:
        return []


def wait(task_id: str, timeout: float = 300.0, interval: float = 1.0) -> dict:
    t0 = time.time()
    last = {}
    while time.time() - t0 < float(timeout):
        last = get(task_id)
        if str(last.get("status") or "") in ("done", "error", "cancelled",
                                             "paused"):
            return last
        time.sleep(max(0.2, float(interval)))
    last.setdefault("status", "timeout")
    last.setdefault("error", "wait_timeout")
    return last


def output_record(task_id: str) -> dict:
    row = get(task_id)
    name = str(row.get("output_name") or "")
    if not name:
        return {}
    try:
        for rec in _outputs().scan():
            if str(rec.get("name") or "") == name:
                return dict(rec)
    except Exception:
        pass
    return {"name": name}


def sa_link(task_id: str) -> dict:
    row = get(task_id)
    out = str(row.get("output_name") or "")
    if not out:
        return {}
    p = Path(out)
    link = p.parent / (p.name.replace(".md", "") + ".sa_link.json")
    try:
        return json.loads(link.read_text(encoding="utf-8"))
    except Exception:
        return {}


def verify(task_id: str) -> dict:
    row = get(task_id)
    rec = output_record(task_id)
    link = sa_link(task_id)
    return {
        "ok": (str(row.get("status") or "") == "done"
               and bool(row.get("output_name"))
               and bool(link.get("session_id"))),
        "task_id": task_id,
        "status": row.get("status"),
        "output_name": row.get("output_name"),
        "output_record": rec,
        "session_id": link.get("session_id"),
        "sa_link": link,
    }


def status() -> dict:
    try:
        tasks = list_tasks(limit=20)
        running = [t for t in tasks
                   if str(t.get("status") or "") in ("running", "queued")]
        st = _outputs().stats()
        return {
            "ok": True,
            "engine_tasks": len(tasks),
            "running": len(running),
            "last_task": (str(tasks[0].get("id")) if tasks else ""),
            "last_status": (str(tasks[0].get("status")) if tasks else ""),
            "outputs": (st.get("count") if isinstance(st, dict) else st),
            "outputs_dir": str(_outputs().OUTPUTS_DIR),
        }
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc)[:200]}
