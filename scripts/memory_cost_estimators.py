# -*- coding: utf-8 -*-
"""Compare cost estimators: lifetime, window100, window20, decay 0.9."""
from __future__ import annotations
import json, math
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
MEM = ROOT / "dgtf_memory" / "autonomy" / "memory.jsonl"

def load():
    rows = []
    for line in MEM.read_text(encoding="utf-8").splitlines():
        if line.strip():
            try:
                rows.append(json.loads(line))
            except Exception:
                pass
    return rows

def arm_cell(r):
    e = r.get("engine") or {}
    return (str(e.get("planner_arm") or ""), int(e.get("planner_tokens") or 0),
            int(e.get("hybrid_elapsed_ms") or 0))

def aggregate(rows, weights=None):
    out = {}
    for i, r in enumerate(rows):
        arm, tok, ms = arm_cell(r)
        if not arm:
            continue
        c = out.setdefault(arm, {"n": 0, "tw": 0.0, "mw": 0.0, "w": 0.0})
        w = 1.0 if weights is None else float(weights(i, len(rows)))
        c["n"] += 1
        c["w"] += w
        c["tw"] += tok * w
        c["mw"] += ms * w
    for c in out.values():
        c["avg_tokens"] = round(c["tw"] / c["w"], 1) if c["w"] else None
        c["avg_ms"] = round(c["mw"] / c["w"], 1) if c["w"] else None
        del c["tw"]; del c["mw"]
    return out

rows = load()
res = {
    "lifetime": aggregate(rows),
    "window100": aggregate(rows[-100:]),
    "window20": aggregate(rows[-20:]),
    "decay0.9": aggregate(rows[-100:],
                          lambda i, n: math.pow(0.9, (n - 1 - i))),
}
print(json.dumps(res, ensure_ascii=True, indent=1))
out = ROOT / "docs" / "reports" / "memory_cost_estimators_20261128.json"
out.write_text(json.dumps(res, ensure_ascii=True, indent=1), encoding="utf-8")
