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


def _cron_field(spec, lo, hi):
    spec = str(spec or "*").strip()
    out = set()
    for part in spec.split(","):
        part = part.strip()
        if not part:
            continue
        step = 1
        if "/" in part:
            part, step_s = part.split("/", 1)
            try:
                step = max(1, int(step_s))
            except Exception:
                step = 1
        if part == "*":
            vals = range(lo, hi + 1)
        elif "-" in part:
            a, b = part.split("-", 1)
            vals = range(int(a), int(b) + 1)
        else:
            vals = [int(part)]
        for v in vals:
            if lo <= v <= hi:
                out.add(v)
    return out or set(range(lo, hi + 1))


def _cron_next(expr, base, limit_days=370, tz_offset=0):
    parts = str(expr or "").split()
    if len(parts) != 5:
        raise ValueError("cron must have 5 fields: m h dom mon dow")
    mins = _cron_field(parts[0], 0, 59)
    hours = _cron_field(parts[1], 0, 23)
    doms = _cron_field(parts[2], 1, 31)
    months = _cron_field(parts[3], 1, 12)
    dows = _cron_field(parts[4].replace("7", "0"), 0, 6)
    off = int(tz_offset or 0) * 60
    t = int((base + off) // 60 * 60) + 60
    for _ in range(int(limit_days) * 24 * 60):
        lt = time.localtime(t)
        if (lt.tm_min in mins and lt.tm_hour in hours and lt.tm_mday in doms
                and lt.tm_mon in months and (lt.tm_wday + 1) % 7 in dows):
            return float(t - off)
        t += 60
    raise ValueError("cron next run not found")


def _next_run(row, base=None):
    base = float(base if base is not None else time.time())
    off = int(row.get("tz_offset") or 0) * 60
    if str(row.get("mode") or "") == "cron":
        return _cron_next(str(row.get("cron") or ""), base,
                          tz_offset=int(row.get("tz_offset") or 0))
    if str(row.get("mode") or "") == "daily":
        at = str(row.get("at_time") or "06:00")
        try:
            hh, mm = [int(x) for x in at.split(":", 1)]
        except Exception:
            hh, mm = 6, 0
        lt = time.localtime(base + off)
        cand = time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday, hh, mm, 0,
                            lt.tm_wday, lt.tm_yday, lt.tm_isdst))
        if cand <= base + 1:
            cand += 86400
        return cand - off
    return base + max(60, int(row.get("interval_seconds") or 3600))


def _next_after(row, status, now):
    """Success resets retries; failure retries up to 3 times at 60s."""
    retries = int(row.get("retry_count") or 0)
    if str(status or "") == "done":
        return _next_run(row, now), 0
    retries += 1
    if retries <= 3:
        return min(now + 60, _next_run(row, now)), retries
    return _next_run(row, now), 0


def add_schedule(task, interval_seconds=3600, backend="dry",
                 permission="read-only", mode="interval", at_time="", cron="",
                 allow_unsafe=False, tz_offset=0):
    task = str(task or "").strip()
    if not task:
        return {"ok": False, "error": "empty_task"}
    try:
        interval = max(60, min(7 * 24 * 3600, int(interval_seconds or 3600)))
    except Exception:
        interval = 3600
    backend = str(backend or "dry")
    permission = str(permission or "read-only")
    if not allow_unsafe and (backend != "dry" or permission != "read-only"):
        return {"ok": False, "error": "unsafe_schedule_requires_allow_unsafe"}
    sid = "sch-" + uuid.uuid4().hex[:10]
    now = time.time()
    mode = str(mode or "interval")
    if mode not in ("interval", "daily", "cron"):
        mode = "interval"
    at_time = str(at_time or "").strip()
    cron = str(cron or "").strip()
    try:
        tz_offset = max(-840, min(840, int(tz_offset or 0)))
    except Exception:
        tz_offset = 0
    row = {"id": sid, "task": task[:4000], "interval_seconds": interval,
           "backend": str(backend or "dry"), "permission": str(permission or "read-only"),
           "mode": mode, "at_time": at_time, "cron": cron, "tz_offset": tz_offset,
           "enabled": True, "created_at": now,
           "last_run_at": None, "last_status": "", "last_run_file": "",
           "missed_runs": 0, "last_missed_at": None,
           "retry_count": 0, "last_error": ""}
    try:
        row["next_run_at"] = _next_run(row, now)
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": "invalid_schedule: %s: %s" % (
            type(exc).__name__, exc)}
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
        cmd = [sys.executable, str(ROOT / "dgtf_engine" / "sa" / "autonomous_runner.py"),
               "--task", str(row.get("task") or ""),
               "--backend", str(row.get("backend") or "dry"),
               "--permission", str(row.get("permission") or "read-only"),
               "--max-steps", "8", "--max-tool-steps", "4",
               "--max-tokens", "60000", "--max-wall", "180"]
        status = ""
        err_text = ""
        err = out.with_suffix(".err")
        with out.open("w", encoding="utf-8") as fh, err.open("w", encoding="utf-8") as eh:
            # ★ 必须抑制控制台窗口：Windows 下裸 Popen 每跑一次任务就弹一个黑窗。
            p = subprocess.Popen(cmd, cwd=str(ROOT), stdin=subprocess.DEVNULL,
                                 stdout=fh, stderr=eh,
                                 text=True, encoding="utf-8", errors="replace",
                                 creationflags=getattr(
                                     subprocess, "CREATE_NO_WINDOW", 0))
            p.wait(timeout=180)
        try:
            err_text = err.read_text(encoding="utf-8", errors="replace").strip()[-2000:]
        except Exception:
            err_text = ""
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
                    r["last_error"] = ("" if status == "done"
                                       else (status or err_text or "no_done_event"))
                    r["next_run_at"], r["retry_count"] = _next_after(r, status, time.time())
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
