# -*- coding: utf-8 -*-
"""V2 圈级调度离线判据：stop / extend / resume。"""
from __future__ import annotations
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "dgtf_engine"))
from dgtf_v2.execution_plane import (RoundScheduler, V2ExecutionPlane,
                                     V2RunPlan)


class RoundExec:
    def __init__(self):
        self.rounds = []

    def execute_round(self, entry, r, prior, ctx):
        self.rounds.append((entry, r))
        return {"r": r, "prior_n": len(prior.get("items") or [])}

    def merge_round(self, entry, agg, one):
        out = dict(agg or {})
        out["items"] = list(out.get("items") or []) + [one["r"]]
        return out

    def finalize(self, entry, data, rounds_run, ctx):
        return {"entry": entry, "rounds_run": rounds_run,
                "items": list(data.get("items") or [])}


def main() -> int:
    plan = V2RunPlan("Q", ["0"], {"0": 2})
    ex = RoundExec()
    out = V2ExecutionPlane(ex).run(plan)
    assert out.results["0"]["rounds_run"] == 2
    assert ex.rounds == [("0", 1), ("0", 2)]
    assert out.rounds_done == {"0": 2}

    # 圈级 stop
    ex = RoundExec()
    rs = RoundScheduler(after_hook=lambda *a: {"action": "stop"})
    out = V2ExecutionPlane(ex, round_scheduler=rs).run(plan)
    assert ex.rounds == [("0", 1)]
    assert out.results["0"]["rounds_run"] == 1

    # 圈级 extend：目标 1，第 1 圈后加 1 圈
    plan1 = V2RunPlan("Q", ["0"], {"0": 1})
    ex = RoundExec()

    def _ext(entry, r, target, one, agg, results):
        return ({"action": "extend", "next_rounds": 2}
                if r == 1 else {"action": "stop"})

    out = V2ExecutionPlane(ex, round_scheduler=RoundScheduler(after_hook=_ext)).run(plan1)
    assert ex.rounds == [("0", 1), ("0", 2)]
    assert out.results["0"]["rounds_run"] == 2

    # 圈级 resume：0 层第 1 圈已完成，只跑第 2 圈
    ex = RoundExec()
    out = V2ExecutionPlane(ex).run(
        plan, initial_round_state={"0": {"rounds_done": 1,
                                         "data": {"items": [1]}}})
    assert ex.rounds == [("0", 2)]
    assert out.results["0"]["rounds_run"] == 2
    assert out.results["0"]["items"] == [1, 2]
    print("TOTAL 0 FAIL V2 round scheduler: fixed/stop/extend/resume")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
