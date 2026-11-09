# -*- coding: utf-8 -*-
"""Minimal Super Agent schedule store + daemon (dry backend default)."""
from __future__ import annotations
import json, subprocess, sys, threading, time, uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCHED_FILE = ROOT / "dgtf_memory" / "agent_schedules.json"
RUN_DIR = ROOT / "dgtf_memory" / "agent_schedule_runs"
LOCK = threading.Lock()
THREAD = None
RUNNING = set()
MAX_RUNNING = 3


def _load():
    try:
        data = json.loads(SCHED_FILE.read_text(encoding="utf-8"))
        return list(data.get("schedules") or [])
    except Exception:
        return []


def _save(rows):
    SCHED_FILE.parent.mkdir(parents=True, exist_ok=True)
    SCHED_FILE.write_text(json.dumps({"schedules": rows}, ensure_ascii=False, indent=1),
                          encoding="utf-8")


def list_schedules():
    with LOCK:
        return _load()


def _next_run(row, base=None):
    base = float(base if base is not None else time.time())
    if str(row.get("mode") or "") == "daily":
        at = str(row.get("at_time") or "06:00")
        try:
            hh, mm = [int(x) for x in at.split(":", 1)]
        except Exception:
            hh, mm = 6, 0
        lt = time.localtime(base)
        cand = time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday, hh, mm, 0,
                            lt.tm_wday, lt.tm_yday, lt.tm_isdst))
        if cand <= base + 1:
            cand += 86400
        return cand
    return base + max(60, int(row.get("interval_seconds") or 3600))


def add_schedule(task, interval_seconds=3600, backend="dry",
                 permission="read-only", mode="interval", at_time=""):
    task = str(task or "").strip()
    if not task:
        return {"ok": False, "error": "empty_task"}
    try:
        interval = max(60, min(7 * 24 * 3600, int(interval_seconds or 3600)))
    except Exception:
        interval = 3600
    sid = "sch-" + uuid.uuid4().hex[:10]
    now = time.time()
    mode = "daily" if str(mode or "") == "daily" else "interval"
    at_time = str(at_time or "").strip()
    row = {"id": sid, "task": task[:4000], "interval_seconds": interval,
           "backend": str(backend or "dry"), "permission": str(permission or "read-only"),
           "mode": mode, "at_time": at_time,
           "enabled": True, "created_at": now,
           "last_run_at": None, "last_status": "", "last_run_file": "",
           "missed_runs": 0, "last_missed_at": None}
    row["next_run_at"] = _next_run(row, now)
    with LOCK:
        rows = _load()
        rows.append(row)
        _save(rows)
    return {"ok": True, "schedule": row}


def delete_schedule(sid):
    sid = str(sid or "")
    with LOCK:
        rows = _load()
        keep = [r for r in rows if str(r.get("id")) != sid]
        _save(keep)
    return {"ok": len(keep) != len(rows)}


def _run_one(row):
    sid = str(row.get("id"))
    try:
        RUN_DIR.mkdir(parents=True, exist_ok=True)
        out = RUN_DIR / (sid + "_" + time.strftime("%Y%m%d_%H%M%S") + ".ndjson")
        cmd = [sys.executable, str(ROOT / "meta_dgtf_agent" / "autonomous_runner.py"),
               "--task", str(row.get("task") or ""),
               "--backend", str(row.get("backend") or "dry"),
               "--permission", str(row.get("permission") or "read-only"),
               "--max-steps", "6", "--max-tool-steps", "2",
               "--max-tokens", "20000", "--max-wall", "120"]
        status = ""
        with out.open("w", encoding="utf-8") as fh:
            p = subprocess.Popen(cmd, cwd=str(ROOT), stdin=subprocess.DEVNULL,
                                 stdout=fh, stderr=subprocess.DEVNULL,
                                 text=True, encoding="utf-8", errors="replace")
            p.wait(timeout=180)
        try:
            for line in out.read_text(encoding="utf-8", errors="replace").splitlines():
                if not line.strip():
                    continue
                try:
                    ev = json.loads(line)
                except Exception:
                    continue
                if ev.get("type") == "done":
                    status = str(ev.get("status") or "")
        except Exception:
            pass
        with LOCK:
            rows = _load()
            for r in rows:
                if str(r.get("id")) == sid:
                    r["last_run_at"] = time.time()
                    r["last_status"] = status
                    r["last_run_file"] = out.name
                    r["next_run_at"] = _next_run(r)
            _save(rows)
    except Exception:
        pass
    finally:
        RUNNING.discard(sid)


def _loop():
    while True:
        try:
            now = time.time()
            for row in list(_load()):
                if not row.get("enabled", True):
                    continue
                sid = str(row.get("id") or "")
                if sid in RUNNING:
                    continue
                if float(row.get("next_run_at") or 0) <= now:
                    if len(RUNNING) >= MAX_RUNNING:
                        continue
                    _interval = max(60, int(row.get("interval_seconds") or 3600))
                    _missed = max(0, int((now - float(row.get("next_run_at") or now)) // _interval))
                    if _missed:
                        with LOCK:
                            _rows = _load()
                            for _r in _rows:
                                if str(_r.get("id")) == sid:
                                    _r["missed_runs"] = int(_r.get("missed_runs") or 0) + _missed
                                    _r["last_missed_at"] = now
                            _save(_rows)
                    RUNNING.add(sid)
                    threading.Thread(target=_run_one, args=(row,), daemon=True).start()
        except Exception:
            pass
        time.sleep(5)


def start():
    global THREAD
    if THREAD is not None and THREAD.is_alive():
        return
    THREAD = threading.Thread(target=_loop, daemon=True)
    THREAD.start()
