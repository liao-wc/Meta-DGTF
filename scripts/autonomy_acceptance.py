#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""P0 acceptance: run N real goals without human intervention.

Each goal is a simple read-only task executed through the real SA core, so the
loop exercises planning/tool/verification/memory rather than a fake runner.
"""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from dgtf_super_agent.src.autonomy.goal_store import GoalStore
from dgtf_super_agent.src.autonomy.loop import AutonomyLoop


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--goals", type=int, default=10)
    ap.add_argument("--tests", default="")
    ap.add_argument("--mode", default="answer",
                    choices=("answer", "project"))
    a = ap.parse_args()
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        (root / "README.md").write_text("# ACCEPTANCE\nline-two\n", encoding="utf-8")
        store = GoalStore(root)
        for i in range(max(1, int(a.goals))):
            if a.mode == "project":
                store.add("项目读取验收 %02d" % (i + 1),
                          "读取 README.md 第一行，只回答内容（第 %d 个目标）"
                          % (i + 1), priority=1, source="acceptance")
            else:
                store.add("回答验收 %02d" % (i + 1),
                          "回答：1+1 等于几？只回答数字（第 %d 个目标）"
                          % (i + 1), priority=1, source="acceptance")
        loop = AutonomyLoop(root, tests=a.tests, interval=0.0)
        reports = loop.run(steps=max(1, int(a.goals)), interval=0.0)
        store.reload()
        goals = store.goals()
        done = sum(1 for g in goals if g.get("status") == "done")
        out = {"schema": "meta_dgtf.autonomy.p0_acceptance.v1",
               "requested": int(a.goals), "done": done,
               "failed": sum(1 for g in goals if g.get("status") == "failed"),
               "memory": loop.memory.stats(), "goals": goals,
               "reports": reports}
        _name = ("autonomy_p0_10_project_goals.json" if a.mode == "project"
                 else "autonomy_p0_10_goals.json")
        path = ROOT / "docs" / "reports" / _name
        path.write_text(json.dumps(out, ensure_ascii=False, indent=1),
                        encoding="utf-8")
        print(json.dumps({"requested": a.goals, "done": done,
                          "failed": out["failed"],
                          "memory": out["memory"]}, ensure_ascii=True,
                         indent=1))
        return 0 if done == int(a.goals) else 1


if __name__ == "__main__":
    raise SystemExit(main())
