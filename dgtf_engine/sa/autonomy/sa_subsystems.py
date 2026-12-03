# -*- coding: utf-8 -*-
"""新增 SA 子系统健康（workflow/team tasks/jobs/subagents/spill/ approvals）。"""
from __future__ import annotations
import json
import time
from pathlib import Path


def _rows_from_json(p: Path) -> list:
    try:
        data = json.loads(p.read_text(encoding="utf-8", errors="replace"))
    except Exception:
        return []
    if isinstance(data, list):
        return [x for x in data if isinstance(x, dict)]
    if isinstance(data, dict):
        for k in ("tasks", "jobs", "items", "records", "rows", "live"):
            v = data.get(k)
            if isinstance(v, list):
                return [x for x in v if isinstance(x, dict)]
    return []


def _row_ts(row: dict) -> float:
    for k in ("updated", "at", "ts", "created", "finished", "started"):
        try:
            v = float(row.get(k) or 0)
        except Exception:
            continue
        if v:
            return v
    return 0.0


def _count_rows(rows, now, stale_s=1800.0):
    counts = {}
    stale = 0
    for row in rows:
        st = str(row.get("status") or "other")
        counts[st] = counts.get(st, 0) + 1
        if st in ("queued", "running", "in_progress", "pending"):
            ts = _row_ts(row)
            if ts and now - ts > stale_s:
                stale += 1
    return counts, stale


def _load_json(p: Path):
    try:
        return json.loads(p.read_text(encoding="utf-8", errors="replace"))
    except Exception:
        return None


def _sa_subsystems(root: Path) -> dict:
    base = root / "dgtf_memory" / "agent_console"
    now = time.time()
    out = {}

    tasks = _rows_from_json(base / "team_tasks.json")
    tc, ts = _count_rows(tasks, now)
    out["team_tasks"] = {"available": bool(tasks),
                         "queued": tc.get("queued", 0),
                         "in_progress": tc.get("in_progress", 0),
                         "completed": tc.get("completed", 0),
                         "failed": tc.get("failed", 0),
                         "stale": ts}

    jobs = _rows_from_json(base / "jobs.json")
    jc, js = _count_rows(jobs, now)
    out["jobs"] = {"available": bool(jobs),
                   "running": jc.get("running", 0),
                   "queued": jc.get("queued", 0),
                   "failed": jc.get("failed", 0), "stale": js}

    hist = []
    hp = base / "workflow_job_history.jsonl"
    if hp.is_file():
        try:
            for line in hp.read_text(encoding="utf-8", errors="replace").splitlines()[-500:]:
                try:
                    x = json.loads(line)
                    if isinstance(x, dict):
                        hist.append(x)
                except Exception:
                    pass
        except Exception:
            pass
    hc, hs = _count_rows(hist, now)
    live_n = 0
    live_stale = 0
    ld = base / "workflow_live"
    if ld.is_dir():
        try:
            for p in list(ld.glob("*.json"))[:100]:
                live_n += 1
                x = _load_json(p)
                if not isinstance(x, dict):
                    continue
                st = str(x.get("status") or "running")
                ts = _row_ts(x)
                if st in ("queued", "running", "in_progress") and ts and now - ts > 1800:
                    live_stale += 1
        except Exception:
            pass
    out["workflow"] = {"available": bool(hist or live_n),
                       "history": len(hist), "live": live_n,
                       "running": hc.get("running", 0),
                       "failed_24h": sum(1 for x in hist
                                         if str(x.get("status")) == "failed"
                                         and now - _row_ts(x) < 86400),
                       "stale_running": hs + live_stale}

    subs = []
    sd = base / "subagents"
    if sd.is_dir():
        for p in list(sd.glob("*.json"))[:100]:
            x = _load_json(p)
            if isinstance(x, dict):
                subs.append(x)
    sc, ss = _count_rows(subs, now)
    out["subagents"] = {"available": bool(subs), "count": len(subs),
                        "running": sc.get("running", 0), "stale": ss}

    cp = base / "sa_context_policy.json"
    cpd = _load_json(cp) if cp.is_file() else None
    out["context_policy"] = {"present": cp.is_file(),
                             "ok": isinstance(cpd, dict)}
    cfgp = base / "config.json"
    cfg = _load_json(cfgp) if cfgp.is_file() else None
    out["config"] = {"present": cfgp.is_file(),
                     "ok": isinstance(cfg, dict),
                     "mode": str((cfg or {}).get("mode") or "")[:40],
                     "profile": str((cfg or {}).get("profile") or "")[:40]}

    spill_dir = root / "dgtf_memory" / "spill"
    spill_files = 0
    spill_mb = 0.0
    if spill_dir.is_dir():
        try:
            for p in list(spill_dir.rglob("*"))[:500]:
                if p.is_file():
                    spill_files += 1
                    try:
                        spill_mb += p.stat().st_size / 1048576.0
                    except Exception:
                        pass
        except Exception:
            pass
    out["spill"] = {"files": spill_files, "mb": round(spill_mb, 1)}

    ap = root / "dgtf_memory" / "autonomy" / "approvals.json"
    apd = _load_json(ap) if ap.is_file() else None
    pending = 0
    if isinstance(apd, dict):
        pending = sum(1 for x in (apd.get("items") or [])
                      if isinstance(x, dict)
                      and str(x.get("status") or "") in ("pending", "open"))
    out["approvals_pending"] = pending

    # DSH 守卫/恢复/会话固定状态（只读）。
    dm = root / "dgtf_memory"
    dg = _load_json(dm / "dsh_guard.json") if (dm / "dsh_guard.json").is_file() else None
    dr = _load_json(dm / "dsh_recovery_state.json") if (dm / "dsh_recovery_state.json").is_file() else None
    dp = _load_json(dm / "dsh_current_pin.json") if (dm / "dsh_current_pin.json").is_file() else None
    _last = (dr or {}).get("last") or {}
    _lt = 0.0
    try:
        _lt = float((dg or {}).get("last_tick") or 0)
    except Exception:  # noqa: BLE001
        _lt = 0.0
    _rat = 0.0
    try:
        _rat = float(_last.get("at") or 0)
    except Exception:  # noqa: BLE001
        _rat = 0.0
    _pat = 0.0
    try:
        _pat = float((dp or {}).get("pinned_at") or 0)
    except Exception:  # noqa: BLE001
        _pat = 0.0
    out["dsh_state"] = {
        "guard": {"present": isinstance(dg, dict),
                  "enabled": bool((dg or {}).get("enabled")),
                  "last_tick_age_s": (round(now - _lt, 1) if _lt else None),
                  "checks": int((dg or {}).get("checks") or 0),
                  "last_error": str((dg or {}).get("last_error")
                                    or "")[:200],
                  "pending_dispatch": str(
                      (dg or {}).get("pending_dispatch") or "")[:120]},
        "recovery": {"present": isinstance(dr, dict),
                     "last_ok": _last.get("ok"),
                     "reason": str(_last.get("reason") or "")[:120],
                     "age_s": (round(now - _rat, 1) if _rat else None),
                     "history": len((dr or {}).get("history") or [])},
        "pin": {"present": isinstance(dp, dict),
                "session_id": str((dp or {}).get("session_id")
                                  or "")[:120],
                "age_s": (round(now - _pat, 1) if _pat else None)},
    }
    return out
