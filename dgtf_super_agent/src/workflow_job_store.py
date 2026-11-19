# -*- coding: utf-8 -*-
"""SA workflow job 的轻量持久化历史（DSH jobs registry 的只读审计适配）。

只记录可审计元数据：job id/owner/status/任务数/阶段/时间/错误。
不落盘完整 result/output，避免把大输出或敏感内容写入 JSONL。
"""
from __future__ import annotations

import json
import os
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
_LOCK = threading.Lock()
MAX_RECORDS = 200


def job_store_path(root=None) -> Path:
    base = Path(root) if root is not None else ROOT
    return base / "dgtf_memory" / "agent_console" / "workflow_job_history.jsonl"


def _record(row: dict) -> dict:
    return {
        "at": time.time(),
        "job_id": str(row.get("id") or row.get("job_id") or ""),
        "owner": str(row.get("owner") or ""),
        "status": str(row.get("status") or ""),
        "tasks": int(row.get("tasks") or 0),
        "stages": list(row.get("stages") or [])[:16],
        "error": str(row.get("error") or "")[:300],
        "count": int((row.get("result") or {}).get("count") or 0)
        if isinstance(row.get("result"), dict) else int(row.get("count") or 0),
        "created_at": float(row.get("created_at") or 0.0),
        "finished_at": float(row.get("finished_at") or 0.0),
    }


def append(row: dict, root=None) -> dict:
    p = job_store_path(root)
    p.parent.mkdir(parents=True, exist_ok=True)
    rec = _record(row)
    with _LOCK:
        try:
            old = p.read_text(encoding="utf-8").splitlines()
        except Exception:
            old = []
        lines = old + [json.dumps(rec, ensure_ascii=False)]
        if len(lines) > MAX_RECORDS:
            lines = lines[-MAX_RECORDS:]
        tmp = p.with_name(p.name + ".tmp")
        tmp.write_text("\n".join(lines) + "\n", encoding="utf-8")
        try:
            os.replace(str(tmp), str(p))
        except Exception:
            p.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return rec


def list_recent(limit: int = 20, root=None) -> list:
    p = job_store_path(root)
    out = []
    try:
        for line in p.read_text(encoding="utf-8").splitlines():
            try:
                rec = json.loads(line)
            except Exception:
                continue
            if isinstance(rec, dict):
                out.append(rec)
    except Exception:
        return []
    return out[-max(1, min(200, int(limit or 20))):]


def _all_records(root=None) -> list:
    p = job_store_path(root)
    out = []
    try:
        for line in p.read_text(encoding="utf-8").splitlines():
            try:
                rec = json.loads(line)
            except Exception:
                continue
            if isinstance(rec, dict):
                out.append(rec)
    except Exception:
        return []
    return out


def reconcile(max_age_s: float = 600.0, root=None, now=None) -> int:
    """把上次进程遗留的 running job 标成 stale，避免永远假装在跑。"""
    now = time.time() if now is None else float(now)
    p = job_store_path(root)
    recs = _all_records(root)
    if not recs:
        return 0
    latest = {}
    for i, rec in enumerate(recs):
        jid = str(rec.get("job_id") or "")
        if jid:
            latest[jid] = i
    changed = []
    for jid, idx in latest.items():
        rec = dict(recs[idx])
        if rec.get("status") != "running":
            continue
        try:
            age = now - float(rec.get("created_at") or rec.get("at") or 0)
        except (TypeError, ValueError):
            age = 0.0
        if age < float(max_age_s):
            continue
        rec["status"] = "stale"
        rec["error"] = "process_lost"
        rec["at"] = now
        changed.append(rec)
    if changed:
        with _LOCK:
            lines = []
            try:
                lines = p.read_text(encoding="utf-8").splitlines()
            except Exception:
                lines = []
            lines += [json.dumps(x, ensure_ascii=False) for x in changed]
            if len(lines) > MAX_RECORDS:
                lines = lines[-MAX_RECORDS:]
            p.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return len(changed)


def clear(root=None) -> None:
    p = job_store_path(root)
    try:
        p.unlink(missing_ok=True)
    except Exception:
        pass
