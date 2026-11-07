# -*- coding: utf-8 -*-
"""本地可观测指标：JSON 持久化，无外部依赖。"""
from __future__ import annotations
import json, os, threading, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
PATH = Path(os.environ.get("DGTF_METRICS_PATH") or ROOT / "dgtf_memory" / "metrics.json")
_LOCK = threading.Lock()


def _load():
    try:
        return json.loads(PATH.read_text(encoding="utf-8")) if PATH.is_file() else {}
    except Exception:
        return {}


def record(name: str, **kw) -> None:
    with _LOCK:
        d = _load()
        row = d.setdefault(str(name), {"count": 0, "last": {}, "durations": []})
        row["count"] = int(row.get("count") or 0) + 1
        row["last"] = {k: v for k, v in kw.items()}
        row["last_ts"] = time.time()
        dur = kw.get("duration_ms")
        if dur is not None:
            arr = row.setdefault("durations", [])
            arr.append(float(dur)); row["durations"] = arr[-100:]
        PATH.parent.mkdir(parents=True, exist_ok=True)
        tmp = PATH.with_suffix(".tmp")
        tmp.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp, PATH)


def snapshot() -> dict:
    d = _load()
    out = {}
    for k, v in d.items():
        ds = v.get("durations") or []
        out[k] = {"count": v.get("count", 0), "last": v.get("last", {}),
                  "last_ts": v.get("last_ts"),
                  "avg_ms": (sum(ds) / len(ds)) if ds else None,
                  "max_ms": max(ds) if ds else None}
    return {"ok": True, "path": str(PATH), "metrics": out}
