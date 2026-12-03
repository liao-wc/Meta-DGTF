# -*- coding: utf-8 -*-
"""Bounded numeric feedback from orchestration outcomes to capability scores."""
from __future__ import annotations

import json
import time
from pathlib import Path

_SCHEMA = "meta_dgtf.super_agent.orchestration_feedback.v1"
_CACHE = {"root": "", "mtime": 0.0, "priors": {}}


def _path(root) -> Path:
    return Path(root or ".") / "dgtf_memory" / "super_agent_arch" / "orchestration_feedback.jsonl"


def record(profile: dict, engine: str, result: dict, root=None,
           mode: str = "") -> bool:
    try:
        p = _path(root)
        p.parent.mkdir(parents=True, exist_ok=True)
        row = {
            "schema": _SCHEMA,
            "ts": time.time(),
            "task_type": str((profile or {}).get("intent") or "chat"),
            "side_effect": str((profile or {}).get("side_effect") or "none"),
            "engine": str(engine or "unknown"),
            "mode": str(mode or ""),
            "ok": bool((result or {}).get("ok")),
            "ms": int((result or {}).get("ms") or 0),
            "quality": ((result or {}).get("meta") or {}).get("quality"),
        }
        with p.open("a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
        return True
    except Exception:
        return False


def priors(root=None) -> dict:
    p = _path(root)
    try:
        mtime = p.stat().st_mtime
    except Exception:
        return {}
    key = str(p)
    if _CACHE["root"] == key and abs(_CACHE["mtime"] - mtime) < 1e-6:
        return dict(_CACHE["priors"])
    stats = {}
    try:
        lines = p.read_text(encoding="utf-8", errors="replace").splitlines()[-800:]
        for line in lines:
            try:
                row = json.loads(line)
            except Exception:
                continue
            if row.get("schema") != _SCHEMA:
                continue
            k = (str(row.get("task_type") or ""), str(row.get("engine") or ""))
            slot = stats.setdefault(k, {"n": 0, "ok": 0, "ms": 0})
            slot["n"] += 1
            slot["ok"] += 1 if row.get("ok") else 0
            slot["ms"] += int(row.get("ms") or 0)
    except Exception:
        return {}
    _CACHE.update(root=key, mtime=mtime, priors=stats)
    return dict(stats)


def adjustment(engine: str, profile: dict, root=None) -> float:
    try:
        stats = priors(root)
        slot = stats.get((str((profile or {}).get("intent") or ""),
                          str(engine or "")))
        if not slot or int(slot.get("n") or 0) < 3:
            return 0.0
        rate = float(slot["ok"]) / max(1, int(slot["n"]))
        return max(-0.3, min(0.3, (rate - 0.5) * 0.6))
    except Exception:
        return 0.0
