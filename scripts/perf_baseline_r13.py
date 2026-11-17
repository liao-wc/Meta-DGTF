# -*- coding: utf-8 -*-
"""Performance baseline aggregation for native vs production packs vs App."""
from __future__ import annotations

import glob
import json
import os
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def _load(p):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8"))
    except Exception:
        return {}


def _median(rows):
    vals = [x for x in rows if isinstance(x, (int, float)) and x > 0]
    if not vals:
        return None
    return round(float(statistics.median(vals)), 3)


def main() -> int:
    native = []
    for name, path in (
            ("native_live_evidence", "docs/reports/native_live_evidence_r12.json"),
            ("native_live_r4", "docs/reports/native_live_r4.json"),
            ("native_live_scheduler", "docs/reports/native_live_r4_scheduler.json"),
            ("native_default_auto", "docs/reports/app_native_default_auto_r22.json"),
            ("native_output_cap", "docs/reports/native_output_cap_r25.json")):
        d = _load(ROOT / path)
        if d:
            native.append({"source": name,
                           "elapsed_s": d.get("elapsed_s"),
                           "steps": d.get("steps"),
                           "answer_chars": d.get("answer_chars")
                           or len(str(d.get("answer") or "")),
                           "cost_cny": d.get("cost_cny")})
    ab = _load(ROOT / "docs/reports/native_answer_ab_r9.json")
    for s in ab.get("samples") or []:
        n = s.get("native") or {}
        native.append({"source": "answer_ab:" + str(s.get("pack"))[:40],
                       "elapsed_s": n.get("elapsed_s"),
                       "steps": n.get("steps"),
                       "answer_chars": n.get("chars"),
                       "cost_cny": None})

    packs = []
    files = sorted(glob.glob(str(ROOT / "outputs" / "*.packed.json")),
                   key=os.path.getmtime, reverse=True)
    for f in files:
        d = _load(f)
        u = d.get("usage") or {}
        w = d.get("wall_s")
        if w or u:
            packs.append({"pack": Path(f).name[:80],
                          "wall_s": w,
                          "cost_cny": u.get("cost_cny"),
                          "llm_calls": u.get("llm_calls")})
    app = _load(ROOT / "docs/perf_sa_latest.json")
    cur = app.get("current") or {}
    out = {
        "schema": "meta_dgtf.native.perf_baseline.v1",
        "native_runs": native,
        "native_summary": {
            "n": len(native),
            "elapsed_s_median": _median([r["elapsed_s"] for r in native]),
            "answer_chars_median": _median([r["answer_chars"] for r in native]),
            "cost_cny_median": _median([r["cost_cny"] for r in native]),
        },
        "production_packs": {
            "n": len(packs),
            "wall_s_median": _median([r["wall_s"] for r in packs]),
            "cost_cny_median": _median([r["cost_cny"] for r in packs]),
            "samples": packs[:10],
        },
        "app_local": {
            "chat_p95_ms": (cur.get("pipeline_chat_ms") or {}).get("p95"),
            "app_dry_p95_ms": (cur.get("app_dry_run_ms") or {}).get("p95"),
            "run_json_p95_bytes": (cur.get("run_json_bytes") or {}).get("p95"),
            "cold_import_ms": cur.get("cold_import_dgtf_arch_ms"),
        },
        "queue_claim": _load(ROOT / "docs/reports/queue_claim_r22.json"),
        "note": ("基线聚合；生产包 wall/cost 与 native 任务不同，"
                 "不可直接当作同任务加速比。"),
    }
    p = ROOT / "docs/reports/perf_baseline_r25.json"
    p.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({"native_summary": out["native_summary"],
                      "production": {k: out["production_packs"][k]
                                     for k in ("n", "wall_s_median",
                                               "cost_cny_median")},
                      "app": out["app_local"]}, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
