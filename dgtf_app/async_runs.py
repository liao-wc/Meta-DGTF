# -*- coding: utf-8 -*-
"""Recovery for isolated async unified runs (async_runs/*.json)."""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

DEFAULT_DIR = (Path(__file__).resolve().parent.parent / "dgtf_memory"
               / "agent_console" / "async_runs")
ACTIVE = {"queued", "running"}


def recover_stale(directory=None, max_age: float = 300.0,
                  now: float | None = None) -> dict:
    """Mark abandoned queued/running async runs as timeout."""
    d = Path(directory) if directory else DEFAULT_DIR
    if not d.is_dir():
        return {"ok": True, "scanned": 0, "recovered": 0, "path": str(d)}
    now = float(now if now is not None else time.time())
    scanned = recovered = 0
    recovered_ids = []
    for p in d.glob("*.json"):
        if p.name.endswith(".tmp"):
            continue
        scanned += 1
        try:
            st = p.stat()
            age = now - float(st.st_mtime)
            data = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            continue
        if not isinstance(data, dict):
            continue
        if str(data.get("status") or "") not in ACTIVE:
            continue
        if age <= float(max_age):
            continue
        data["status"] = "timeout"
        data["error"] = "stale_async_run"
        data["final"] = ("该异步任务超过 %d 秒未完成，已标记 timeout；"
                         "可重新提交。" % int(max_age))
        data["recovered_at"] = now
        try:
            tmp = p.with_suffix(".tmp")
            tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1),
                           encoding="utf-8")
            os.replace(tmp, p)
            recovered += 1
            recovered_ids.append(str(data.get("id") or p.stem))
        except Exception:
            pass
    return {"ok": True, "scanned": scanned, "recovered": recovered,
            "recovered_ids": recovered_ids[:20], "path": str(d)}
