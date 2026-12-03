# -*- coding: utf-8 -*-
"""Run store for the new 11-layer runs + legacy v2main snapshots.

Replaces the old agent_console.v2main_history/stats/health/export bookkeeping
without changing the artifact schema.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

SCHEMA = "meta_dgtf.super_agent.runstore.v1"
_LIST_CACHE = {}
_LIST_TTL = 1.5


def runs_root(root=None) -> Path:
    return Path(root or ".") / "dgtf_memory" / "super_agent_runs"


def legacy_root(root=None) -> Path:
    return Path(root or ".") / "runs" / "v2main"


def _load(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8", errors="replace"))
    except Exception:
        return None


def _new_row(arch: dict, path: Path) -> dict:
    engine = dict(arch.get("engine") or {})
    pub = dict(arch.get("publication") or {})
    audit = dict(arch.get("audit") or {})
    return {
        "id": str(arch.get("run_id") or path.parent.name),
        "task": str(arch.get("task") or "")[:400],
        "status": str(arch.get("status") or ""),
        "stop_reason": str(arch.get("stop_reason") or ""),
        "created": float(arch.get("created_at") or 0),
        "finished": float(arch.get("finished_at") or 0),
        "backend": str(engine.get("backend") or ""),
        "engine": str((arch.get("decision") or {}).get("engine") or ""),
        "chars": len(str(arch.get("answer") or "")),
        "published": bool(pub.get("published")),
        "audit": str(audit.get("status") or ""),
        "legacy": bool(arch.get("legacy")),
        "dir": str(path.parent),
        "schema": str(arch.get("schema") or ""),
    }


def _legacy_row(raw: dict, path: Path) -> dict:
    r = dict(raw or {})
    return {
        "id": str(r.get("run_id") or path.stem),
        "task": str(r.get("task") or r.get("question") or "")[:400],
        "status": str(r.get("status") or ""),
        "stop_reason": str(((r.get("review") or {}).get("stop_reason"))
                           or ""),
        "created": float(path.stat().st_mtime),
        "finished": float(path.stat().st_mtime),
        "backend": "v2main",
        "engine": "legacy_v2main",
        "chars": len(str(r.get("answer") or "")),
        "published": False,
        "audit": "",
        "legacy": True,
        "dir": str(path),
        "schema": str(r.get("schema") or ""),
    }


def read_run(root, run_id: str):
    rid = str(run_id or "").strip()
    if not rid:
        return None
    p = runs_root(root) / rid / "run.json"
    if p.is_file():
        return _load(p)
    p = legacy_root(root) / (rid + ".json")
    if p.is_file():
        return _load(p)
    return None


def list_runs(root, limit: int = 50, include_legacy: bool = True) -> list:
    key = (str(Path(root or ".").resolve()), int(limit or 50), bool(include_legacy))
    hit = _LIST_CACHE.get(key)
    if hit and time.time() - hit[0] <= _LIST_TTL:
        return [dict(x) for x in hit[1]]
    rows = []
    base = runs_root(root)
    if base.is_dir():
        for p in base.glob("*/run.json"):
            data = _load(p)
            if isinstance(data, dict):
                rows.append(_new_row(data, p))
    if include_legacy:
        lb = legacy_root(root)
        if lb.is_dir():
            for p in lb.glob("*.json"):
                data = _load(p)
                if isinstance(data, dict):
                    rows.append(_legacy_row(data, p))
    rows.sort(key=lambda x: float(x.get("created") or 0), reverse=True)
    out = rows[:max(1, int(limit or 50))]
    if len(_LIST_CACHE) > 64:
        _LIST_CACHE.clear()
    _LIST_CACHE[key] = (time.time(), [dict(x) for x in out])
    return out


def stats(root) -> dict:
    rows = list_runs(root, limit=5000)
    by_status = {}
    for r in rows:
        by_status[r["status"]] = by_status.get(r["status"], 0) + 1
    ok = sum(1 for r in rows if r["status"] in ("pass", "warn", "done"))
    chars = sum(int(r.get("chars") or 0) for r in rows)
    return {"schema": SCHEMA, "total": len(rows),
            "ok": ok, "failed": len(rows) - ok,
            "legacy": sum(1 for r in rows if r.get("legacy")),
            "by_status": by_status,
            "avg_chars": round(chars / len(rows), 1) if rows else 0.0,
            "latest_at": rows[0]["created"] if rows else 0.0}


def health(root) -> dict:
    rows = list_runs(root, limit=1)
    last = rows[0] if rows else {}
    age = (time.time() - float(last.get("created") or 0)) if last else None
    return {"ok": bool(runs_root(root).is_dir() or legacy_root(root).is_dir()),
            "latest_id": str(last.get("id") or ""),
            "latest_status": str(last.get("status") or ""),
            "latest_age_s": round(age, 1) if age is not None else None,
            "store": str(runs_root(root))}


def detail(root, run_id: str) -> dict:
    data = read_run(root, run_id)
    if not isinstance(data, dict):
        return {"ok": False, "error": "run_not_found", "run_id": str(run_id)}
    return {"ok": True, "run_id": str(run_id), "run": data}


def export(root, run_id: str, limit_artifacts: int = 50) -> dict:
    d = detail(root, run_id)
    if not d.get("ok"):
        return d
    art = []
    run = d.get("run") or {}
    pub_dir = Path(str((run.get("publication") or {}).get("dir") or ""))
    if not pub_dir.is_dir():
        pub_dir = runs_root(root) / str(run_id)
    if pub_dir.is_dir():
        for p in sorted(pub_dir.iterdir()):
            if p.is_file():
                art.append({"name": p.name, "bytes": p.stat().st_size})
    return {"ok": True, "run_id": str(run_id), "run": run,
            "artifacts": art[:max(1, int(limit_artifacts or 50))]}