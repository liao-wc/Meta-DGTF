# -*- coding: utf-8 -*-
"""Recover Super Agent state after a DSH process stop/restart.

Pure functions over the App's JSON state; no DSH RPC required, so this can run
while DSH is down. The App watchdog calls it when DSH base/health changes.
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
UNIFIED = ROOT / "dgtf_memory" / "agent_console" / "super_agent_unified_control.json"
QUEUE = ROOT / "dgtf_memory" / "closed_loop" / "dsh_queue.json"
STATE = ROOT / "dgtf_memory" / "dsh_recovery_state.json"

DISCONNECT_MARKERS = (
    "任务已停止dsh", "任务已停止 dsh", "dsH 进程", "dsh 进程",
    "本轮已中止", "未完成的工具调用结果未知", "dsh process",
    "dsh_restarted", "dsh_unavailable", "not_dsh",
)


def is_dsh_disconnect_error(text: str) -> bool:
    low = str(text or "").lower()
    return any(str(m).lower() in low for m in DISCONNECT_MARKERS)


def _write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, path)


def recover_unified_control(reason: str = "dsh_process_restart",
                            path: Path = UNIFIED) -> dict:
    if not path.is_file():
        return {"ok": True, "recovered": 0, "skipped": "missing"}
    try:
        data = json.loads(path.read_text(encoding="utf-8")) or {}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc)[:200]}
    rows = list(data.get("runs") or [])
    latest = data.get("latest")
    if isinstance(latest, dict):
        rows.append(latest)
    recovered = 0
    now = time.time()
    for row in rows:
        if not isinstance(row, dict):
            continue
        if str(row.get("status") or "") not in ("running", "queued"):
            continue
        row["status"] = "interrupted"
        row["stage"] = "interrupted"
        row["finished_at"] = now
        row["recovery_reason"] = str(reason or "dsh_process_restart")
        row["recovery_at"] = now
        note = ("\n\n[DSH 进程在本轮完成前退出，未完成的工具调用结果未知；"
                "任务已标记 interrupted，可重新发起。]")
        row["final"] = (str(row.get("final") or "") + note).strip()
        recovered += 1
    if recovered:
        _write_json(path, data)
    return {"ok": True, "recovered": recovered, "path": str(path)}


def recover_team_queue(reason: str = "dsh_process_restart",
                       path: Path = QUEUE) -> dict:
    if not path.is_file():
        return {"ok": True, "recovered": 0, "skipped": "missing"}
    try:
        data = json.loads(path.read_text(encoding="utf-8")) or {}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc)[:200]}
    rows = data.get("rows") if isinstance(data, dict) else data
    recovered = 0
    requeued = 0
    failed = 0
    now = time.time()
    for row in rows or []:
        if not isinstance(row, dict):
            continue
        if str(row.get("status") or "") != "submitting":
            continue
        started = float(row.get("started_at") or 0)
        hb = float(row.get("heartbeat_at") or 0)
        last = max(started, hb)
        age = now - last if last else 9999
        attempts = int(row.get("retry_count") or row.get("attempts") or 0)
        if age <= 180 and attempts < 2:
            row["status"] = "pending"
            row["retry_count"] = attempts + 1
            row["requeued_after_dsh_recovery"] = True
            row["recovery_reason"] = str(reason or "dsh_process_restart")
            row["started_at"] = 0
            row["error"] = None
            row["finished_at"] = None
            requeued += 1
        else:
            row["status"] = "failed"
            row["error"] = str(reason or "dsh_process_restart")
            row["recovery_reason"] = str(reason or "dsh_process_restart")
            row["finished_at"] = now
            failed += 1
        recovered += 1
    if recovered:
        _write_json(path, data)
    return {"ok": True, "recovered": recovered, "requeued": requeued,
            "failed": failed, "path": str(path)}


def requeue_degraded_team(path: Path = QUEUE, max_retry: int = 2) -> dict:
    """When DSH recovers, put degraded team tasks back into the queue once."""
    if not path.is_file():
        return {"ok": True, "requeued": 0, "skipped": "missing"}
    try:
        data = json.loads(path.read_text(encoding="utf-8")) or {}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc)[:200]}
    rows = data.get("rows") if isinstance(data, dict) else data
    requeued = 0
    for row in rows or []:
        if not isinstance(row, dict):
            continue
        if not row.get("degraded_dsh") and not row.get("dsh_retry_pending"):
            continue
        if int(row.get("retry_count") or 0) >= int(max_retry):
            row["dsh_retry_pending"] = False
            continue
        row["status"] = "pending"
        row["error"] = None
        row["fallback"] = None
        row["fallback_error"] = None
        row["answer"] = ""
        row["retry_count"] = int(row.get("retry_count") or 0) + 1
        row["requeued_after_dsh_recovery"] = True
        row["dsh_retry_pending"] = False
        row["degraded_dsh"] = False
        row["started_at"] = None
        row["finished_at"] = None
        requeued += 1
    if requeued:
        _write_json(path, data)
    return {"ok": True, "requeued": requeued, "path": str(path)}


def recover_all(reason: str = "dsh_process_restart") -> dict:
    a = recover_unified_control(reason)
    b = recover_team_queue(reason)
    out = {"ok": bool(a.get("ok") and b.get("ok")),
           "reason": str(reason or "dsh_process_restart"),
           "at": time.time(),
           "unified_recovered": int(a.get("recovered") or 0),
           "team_recovered": int(b.get("recovered") or 0),
           "unified": a, "team": b}
    try:
        state = {}
        if STATE.is_file():
            state = json.loads(STATE.read_text(encoding="utf-8")) or {}
        state["last"] = out
        state["history"] = (list(state.get("history") or []) + [out])[-20:]
        _write_json(STATE, state)
    except Exception:
        pass
    return out


def status() -> dict:
    try:
        state = json.loads(STATE.read_text(encoding="utf-8")) if STATE.is_file() else {}
    except Exception:
        state = {}
    return {"ok": True, "state": state,
            "markers": list(DISCONNECT_MARKERS)}
