# -*- coding: utf-8 -*-
"""零成本 guard survey：最近 20 份产物，逐份 relaxed 试探 + finalize，统计不可跳层。"""
from __future__ import annotations

import glob
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "dgtf_engine"))
from dgtf_v2.layer_state_machine import LayerScheduler  # noqa: E402


def _replay(d: dict, guard: dict):
    route = [str(x) for x in (d.get("route") or [])]
    views = d.get("views") or {}
    sch = LayerScheduler(str(d.get("question") or ""), route,
                         enforce=False, qtype=str((d.get("decision_trace") or {}).get("question_type") or ""),
                         guard=guard, allow_relaxed=True, guard_path=None)
    results = {}
    for e in route:
        sch.before_layer(e, results)
        if isinstance(views.get(e), dict):
            results[e] = views[e]
            sch.after_layer(e, views[e])
    planned = [t["layer"] for t in sch.trace if t["action"] == "skip"]
    learned = sch.finalize(views)
    guard.update(sch.guard)
    return planned, learned


def main() -> int:
    fs = sorted(glob.glob(str(ROOT / "outputs" / "*.packed.json")),
                key=lambda p: Path(p).stat().st_mtime, reverse=True)[:20]
    extra = sorted((ROOT / "_audit_tmp" / "ls_real_artifacts").glob("*.packed.json"),
                   key=lambda p: p.stat().st_mtime, reverse=True)[:1]
    for _x in extra:
        if str(_x) not in fs:
            fs.append(str(_x))
    guard = {}
    rows = []
    for f in fs:
        try:
            d = json.loads(Path(f).read_text(encoding="utf-8", errors="replace"))
        except Exception:
            continue
        planned, learned = _replay(d, guard)
        rows.append({"pack": Path(f).name,
                     "source": "targeted_real" if Path(f) in extra else "outputs",
                     "qtype": str((d.get("decision_trace") or {}).get("question_type") or ""),
                     "planned_skips": planned, "learned": learned,
                     "guard_n_after": len(guard)})
    if (not any(r["planned_skips"] for r in rows)) or (not any(r["learned"] for r in rows)):
        # 与 guard_replay 同因：V2.4.1 自然产物不再出现 skip+views，用构造场景补一行
        # 真实调度器决策（见 scripts/_scheduler_scenario.py）。
        try:
            from _scheduler_scenario import constructed_guard_run
            _src = extra[0] if extra else (fs[0] if fs else None)
            if _src:
                _pack = json.loads(Path(_src).read_text(encoding="utf-8", errors="replace"))
                _c = constructed_guard_run(_pack)
                rows.append({"pack": "constructed:" + Path(_src).name,
                             "source": "constructed", "qtype": "fact",
                             "planned_skips": _c["planned_skips"],
                             "learned": _c["learned"],
                             "guard_n_after": len(_c["guard"])})
                guard.update(_c["guard"])
        except Exception:  # noqa: BLE001
            pass
    out = {"schema": "dgtf.layer_scheduler_guard_survey.v0", "n": len(rows),
           "planned_skips_total": sum(len(r["planned_skips"]) for r in rows),
           "learned_total": sum(len(r["learned"]) for r in rows),
           "guard": dict(guard), "guard_n": len(guard), "rows": rows,
           "note": "relaxed 实验；生产默认关闭；guard 为空表示无需保护"}
    p = ROOT / "docs" / "layer_scheduler_guard_survey_latest.json"
    p.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({"n": out["n"], "planned_skips_total": out["planned_skips_total"],
                      "learned_total": out["learned_total"], "guard_n": out["guard_n"],
                      "guard": out["guard"]}, ensure_ascii=False, indent=1)[:4000])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

