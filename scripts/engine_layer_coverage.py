# -*- coding: utf-8 -*-
"""Aggregate engine 11-layer evidence coverage from real autonomy goals."""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GOALS = ROOT / "dgtf_memory" / "autonomy" / "goals.json"
OUT = ROOT / "docs" / "reports" / "engine_layer_coverage_20261128.json"


def main() -> int:
    data = json.loads(GOALS.read_text(encoding="utf-8"))
    goals = data.get("goals") or []
    layers = {str(i): {"seen": 0, "done": 0, "failed": 0} for i in range(1, 12)}
    rt_observed = Counter()
    rt_critical = Counter()
    evidence = Counter()
    n = 0
    mem_path = ROOT / "dgtf_memory" / "autonomy" / "memory.jsonl"
    mem_rows = []
    if mem_path.is_file():
        for line in mem_path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                try:
                    mem_rows.append(json.loads(line))
                except Exception:  # noqa: BLE001
                    pass
    for row in mem_rows:
        eng = row.get("engine")
        eng = eng if isinstance(eng, dict) else {}
        for k, v in (eng.get("evidence_types") or {}).items():
            evidence[str(k)] += int(v or 0)
        for lr in (eng.get("layer_chain") or []):
            lid = str(lr.get("layer") or "")
            if lid in layers:
                layers[lid]["seen"] += 1
                if str(lr.get("status")) == "done":
                    layers[lid]["done"] += 1
    for g in goals:
        if str(g.get("status")) not in ("done", "failed", "blocked"):
            continue
        n += 1
        res = g.get("result") or {}
        dnt = res.get("dnt") or {}
        runtime = dnt.get("layer_runtime") or {}
        seen = set()
        for lid in (runtime.get("observed") or {}):
            lid = str(lid)
            rt_observed[lid] += 1
            if lid in layers:
                layers[lid]["seen"] += 1
                layers[lid]["done"] += 1
            seen.add(lid)
        for row in (runtime.get("critical_missing") or []):
            rt_critical[str(row.get("layer"))] += 1
            lid = str(row.get("layer"))
            if lid in layers:
                layers[lid]["failed"] += 1
        eng = res.get("engine")
        eng = eng if isinstance(eng, dict) else {}
        _meta = res.get("meta")
        _meta = _meta if isinstance(_meta, dict) else {}
        for src in (eng.get("evidence_types") or {},
                    (_meta.get("evidence_types") or {})):
            for k, v in (src or {}).items():
                evidence[str(k)] += int(v or 0)
        for row in (eng.get("layer_chain") or []):
            lid = str(row.get("layer") or "")
            if lid in layers and lid not in seen:
                layers[lid]["seen"] += 1
                if str(row.get("status")) == "done":
                    layers[lid]["done"] += 1
    n += len(mem_rows)
    out = {"schema": "engine_layer_coverage_v1", "goals": n,
           "memory_rows": len(mem_rows),
           "layers": layers, "evidence_types": dict(evidence),
           "runtime_observed": dict(rt_observed),
           "runtime_critical_missing": dict(rt_critical),
           "runtime_covered": len(rt_observed),
           "covered": sum(1 for v in layers.values() if v["seen"]),
           "total_layers": len(layers)}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=1))
    return 0 if out["covered"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
