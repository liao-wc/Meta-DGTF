# -*- coding: utf-8 -*-
"""团队状态机 dry-run 回归：skip / tension / subroute / synthesis。"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from meta_dgtf_agent.contracts import StepResult
from meta_dgtf_agent.team import StatefulChainTeam


class Rec:
    def __init__(self, phase, data_factory=None):
        self.phase = phase
        self.data_factory = data_factory or (lambda n: {})
        self.n = 0

    def execute(self, step, state):
        self.n += 1
        return StepResult(step.step_id, True, summary="layer-" + step.step_id,
                          evidence=[{"phase": step.step_id}],
                          carry=["carry-after-" + step.step_id],
                          data=self.data_factory(self.n) or {})


def make_team(case_id):
    if case_id == "tension":
        def d0(n):
            return {"threads": ["t1"], "candidates": ["c1"]}
        def db(n):
            return {"threads": ["t1"], "actions": ["a1"], "decision": "d1"}
        execs = {"0": Rec("0", d0), "1": Rec("1"), "both": Rec("both", db),
                 "all": Rec("all", db)}
    elif case_id == "subroute":
        def d1(n):
            return ({"subroute": ["0", "1"], "subroute_why": "eval"}
                    if n == 1 else {})
        execs = {p: Rec(p) for p in ("0", "1", "both", "all")}
        execs["1"] = Rec("1", d1)
    else:
        execs = {p: Rec(p) for p in ("0", "1", "both", "all")}
    return StatefulChainTeam(execs)


def main() -> int:
    cases = json.loads((Path(__file__).parent / "team_cases.json").read_text(encoding="utf-8"))
    rows = []
    for c in cases:
        out = make_team(c["id"]).run("eval-" + c["id"])
        sm = out["state_machine"]
        syn = out["synthesis"]
        ok = True
        detail = {}
        if "expect_executed" in c:
            ok = ok and sm["executed"] == c["expect_executed"]
            detail["executed"] = sm["executed"]
        if "expect_skipped" in c:
            ok = ok and syn["skipped"] == c["expect_skipped"]
            detail["skipped"] = syn["skipped"]
        if c.get("expect_frame"):
            ok = ok and any(x["action"] == "frame_enter" for x in sm["trace"])
            detail["frames"] = [x["action"] for x in sm["trace"]
                                if x["action"].startswith("frame_")]
        rows.append({"id": c["id"], "ok": ok, "detail": detail})
    passed = sum(1 for r in rows if r["ok"])
    print(json.dumps({"schema": "meta_dgtf_agent.team_eval.v1",
                      "n": len(rows), "pass": passed,
                      "fail": len(rows) - passed, "rows": rows},
                     ensure_ascii=False, indent=2))
    return 0 if passed == len(rows) else 1


if __name__ == "__main__":
    raise SystemExit(main())
