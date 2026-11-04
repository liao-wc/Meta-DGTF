# -*- coding: utf-8 -*-
"""零成本 runtime replay：用已归档 packed 重放 layer 状态机的 shadow 决策。

不是重新跑引擎；只回答“若状态机在运行时生效，它会在哪些 entry 上跳过/保留”。
"""
from __future__ import annotations

import glob
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "dgtf_engine"))
from dgtf_v2.layer_state_machine import LayerScheduler  # noqa: E402


def replay_pack(d: dict, guard: dict | None = None) -> dict:
    route = [str(x) for x in (d.get("route") or [])]
    views = d.get("views") or {}
    sch = LayerScheduler(str(d.get("question") or ""), route,
                         enforce=False, entry_policy="ascend",
                         qtype=str((d.get("decision_trace") or {}).get("question_type") or ""),
                         guard=guard if guard is not None else {})
    results = {}
    trace = []
    for e in route:
        dec = sch.before_layer(e, results)
        rec = {"layer": e, "planned": dec.get("action"), "why": dec.get("why")}
        trace.append(rec)
        # replay 实际层 view（若存在）
        if isinstance(views.get(e), dict):
            results[e] = views[e]
            sch.after_layer(e, views[e])
    sch.finalize(views)
    skipped = [t["layer"] for t in trace if t["planned"] == "skip"]
    both = views.get("both") if isinstance(views.get("both"), dict) else {}
    threads = len((both or {}).get("threads") or [])
    risks = []
    if "both" in skipped and threads > 0:
        risks.append("skip_both_with_threads")
    if "all" in skipped and str((d.get("decision_trace") or {}).get("question_type") or "") == "decision":
        risks.append("skip_all_with_decision")
    return {"route": route, "planned_skips": skipped, "risks": risks,
            "trace": trace}


def main() -> int:
    fs = sorted(glob.glob(str(ROOT / "outputs" / "*.packed.json")),
                key=lambda p: Path(p).stat().st_mtime, reverse=True)[:20]
    guard = {}
    rows = []
    for f in fs:
        try:
            d = json.loads(Path(f).read_text(encoding="utf-8", errors="replace"))
        except Exception:
            continue
        r = replay_pack(d, guard)
        r["pack"] = Path(f).name
        rows.append(r)
    out = {"schema": "dgtf.layer_scheduler_replay.v0", "n": len(rows),
           "entries": sum(len(r["route"]) for r in rows),
           "planned_skips": sum(len(r["planned_skips"]) for r in rows),
           "risk_rows": sum(1 for r in rows if r["risks"]),
           "rows": rows, "guard": dict(guard),
           "note": "离线重放 shadow 决策；没有重新跑引擎；不能证明省层不降质"}
    p = ROOT / "docs" / "layer_scheduler_replay_latest.json"
    p.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({"n": out["n"], "entries": out["entries"],
                      "planned_skips": out["planned_skips"],
                      "risk_rows": out["risk_rows"],
                      "guard": out["guard"],
                      "examples": rows[:4]}, ensure_ascii=False, indent=1)[:5000])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

