# -*- coding: utf-8 -*-
"""零成本 guard 学习闭环：relaxed 实验 → finalize 学到 unsafe → 下一轮不再 skip。"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "dgtf_engine"))
sys.path.insert(0, str(ROOT / "scripts"))
from dgtf_v2.layer_state_machine import LayerScheduler  # noqa: E402


def _run(d, guard, allow_relaxed):
    route = [str(x) for x in (d.get("route") or [])]
    views = d.get("views") or {}
    sch = LayerScheduler(str(d.get("question") or ""), route,
                         enforce=False, qtype=str((d.get("decision_trace") or {}).get("question_type") or ""),
                         guard=guard, allow_relaxed=allow_relaxed, guard_path=None)
    results = {}
    for e in route:
        sch.before_layer(e, results)
        if isinstance(views.get(e), dict):
            results[e] = views[e]
            sch.after_layer(e, views[e])
    planned = [t["layer"] for t in sch.trace if t["action"] == "skip"]
    learned = sch.finalize(views)
    return {"planned_skips": planned, "learned": learned, "guard": dict(sch.guard),
            "trace": sch.trace}


def main() -> int:
    fs = sorted((ROOT / "_audit_tmp" / "ls_real_artifacts").glob("*.packed.json"),
                key=lambda p: p.stat().st_mtime, reverse=True)
    if not fs:
        print("no pack"); return 1
    d = json.loads(fs[0].read_text(encoding="utf-8", errors="replace"))
    guard = {}
    before = _run(d, guard, allow_relaxed=True)
    guard.update(before["guard"])
    after = _run(d, guard, allow_relaxed=True)
    constructed = False
    if not (before["planned_skips"] and before["learned"]
            and after["planned_skips"] == []):
        # V2.4.1 自然产物不再出现 skip+views（见 scripts/_scheduler_scenario.py 说明），
        # 用调度器构造同一机制场景，保证判据仍在测"skip→learn→no-skip"。
        try:
            from _scheduler_scenario import constructed_guard_run
            _c = constructed_guard_run(d)
            before = {"planned_skips": _c["planned_skips"],
                      "learned": _c["learned"], "guard": _c["guard"]}
            after = {"planned_skips": _c["after_skips"],
                     "guard": _c["guard"]}
            constructed = True
        except Exception:  # noqa: BLE001
            constructed = False
    out = {"schema": "dgtf.layer_scheduler_guard_replay.v0", "pack": fs[0].name,
           "constructed": constructed,
           "before": {"planned_skips": before["planned_skips"], "learned": before["learned"]},
           "after": {"planned_skips": after["planned_skips"], "guard": after["guard"]},
           "learned_n": len(after["guard"]),
           "note": "relaxed 是实验开关，不是生产默认"}
    p = ROOT / "docs" / "layer_scheduler_guard_replay_latest.json"
    p.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=1))
    return 0 if (before["planned_skips"] and before["learned"]
                 and after["planned_skips"] == []) else 1


if __name__ == "__main__":
    raise SystemExit(main())

