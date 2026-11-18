# -*- coding: utf-8 -*-
"""Runtime statistics for dynamic orchestration choices (online optimization)."""
from __future__ import annotations

import json
import os
import time
from pathlib import Path


def _path(root) -> Path:
    return Path(root).resolve() / "dgtf_memory" / "autonomy" / "orchestration_stats.json"


def _load(root) -> dict:
    try:
        return json.loads(_path(root).read_text(encoding="utf-8"))
    except Exception:
        return {"schema": "meta_dgtf.orchestration.stats.v1", "modes": {}}


def _save(root, data: dict) -> None:
    p = _path(root)
    p.parent.mkdir(parents=True, exist_ok=True)
    try:
        tmp = p.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1),
                       encoding="utf-8")
        os.replace(str(tmp), str(p))
    except Exception:
        pass


def key(plan: dict) -> str:
    layers = ",".join(plan.get("layers") or [])
    return "%s|%s" % (plan.get("mode") or "native", layers)


def record(root, plan: dict, elapsed_ms: float, ok: bool,
           tokens: int = 0) -> dict:
    data = _load(root)
    k = key(plan or {})
    row = data.setdefault("modes", {}).setdefault(k, {
        "mode": (plan or {}).get("mode") or "native",
        "layers": (plan or {}).get("layers") or [],
        "task_class": (plan or {}).get("task_class") or "",
        "n": 0, "ok": 0, "fail": 0, "avg_ms": 0.0, "tokens": 0,
        "last_at": ""})
    if (plan or {}).get("task_class"):
        row["task_class"] = str((plan or {}).get("task_class"))[:40]
    ms = max(0.0, float(elapsed_ms or 0))
    row["n"] = int(row.get("n") or 0) + 1
    if ok:
        row["ok"] = int(row.get("ok") or 0) + 1
    else:
        row["fail"] = int(row.get("fail") or 0) + 1
    row["avg_ms"] = round(((float(row.get("avg_ms") or 0)
                            * (row["n"] - 1) + ms) / row["n"]), 1)
    row["tokens"] = int(row.get("tokens") or 0) + int(tokens or 0)
    row["last_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    _save(root, data)
    return row


def snapshot(root) -> dict:
    data = _load(root)
    rows = list((data.get("modes") or {}).values())
    rows.sort(key=lambda r: (int(r.get("fail") or 0), -int(r.get("ok") or 0),
                             float(r.get("avg_ms") or 0)))
    return {"schema": "meta_dgtf.orchestration.stats.v1",
            "modes": rows[:20]}


def best(root, mode: str = "") -> dict:
    rows = [r for r in snapshot(root)["modes"]
            if not mode or str(r.get("mode")) == mode]
    return rows[0] if rows else {}
