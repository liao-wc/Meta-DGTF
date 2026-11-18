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
                    choices=("answer", "project", "complex"))
    ap.add_argument("--complex-files", type=int, default=3,
                    help="complex 模式每个目标交付的文件数（>=2）")
    a = ap.parse_args()
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        (root / "README.md").write_text("# ACCEPTANCE\nline-two\n", encoding="utf-8")
        from dgtf_super_agent.src.autonomy.complex_runner import make_runner
        from dgtf_super_agent.src.autonomy.human_channel import HumanChannel
        from dgtf_super_agent.src.autonomy.safety import SafetyGate
        store = GoalStore(root)
        runner = None
        if a.mode == "complex":
            nfiles = max(2, int(a.complex_files))
            for i in range(max(1, int(a.goals))):
                decls = " ".join(
                    "file=docs/reports/complex_%02d_%d.json" % (i + 1, j)
                    for j in range(1, nfiles + 1))
                # ★ 目标说明同时给出 file= 声明（runner 消费）与真实路径
                # （verifier._check_outputs 正则消费）——生产→消费两步都覆盖。
                # 不设 success_criteria：policy.build_task 会因 criteria 自动
                # 挂 tests=autonomy，而隔离 root 里没有项目测试目录 → 假失败。
                # 多文件验收由 verifier._check_outputs 逐文件核对覆盖。
                store.add("多文件重构验收 %02d" % (i + 1),
                          "创建并校验 %d 个交付文件：%s。每文件须非空且内容自洽。"
                          % (nfiles, decls), priority=1, source="acceptance-complex")
            runner = make_runner(root)
        else:
            for i in range(max(1, int(a.goals))):
                if a.mode == "project":
                    store.add("项目读取验收 %02d" % (i + 1),
                              "读取 README.md 第一行，只回答内容（第 %d 个目标）"
                              % (i + 1), priority=1, source="acceptance")
                else:
                    store.add("回答验收 %02d" % (i + 1),
                              "回答：1+1 等于几？只回答数字（第 %d 个目标）"
                              % (i + 1), priority=1, source="acceptance")
        loop = AutonomyLoop(root, tests=a.tests, interval=0.0,
                            runner=runner, human_channel=HumanChannel(root),
                            safety_gate=SafetyGate(root))
        reports = loop.run(steps=max(1, int(a.goals)), interval=0.0)
        store.reload()
        goals = store.goals()
        done = sum(1 for g in goals if g.get("status") == "done")
        # complex 模式额外统计 verifier 证据里的 output 文件数，防止"假 done"。
        evidence_files = 0
        if a.mode == "complex":
            for r in reports:
                ev = ((r.get("verified") or {}).get("evidence") or [])
                evidence_files += sum(1 for x in ev if str(x).startswith("output:"))
        out = {"schema": "meta_dgtf.autonomy.p0_acceptance.v1",
               "mode": a.mode, "requested": int(a.goals), "done": done,
               "failed": sum(1 for g in goals if g.get("status") == "failed"),
               "evidence_files": evidence_files,
               "memory": loop.memory.stats(), "goals": goals,
               "reports": reports}
        _name = ("autonomy_p0_complex_goals.json" if a.mode == "complex"
                 else "autonomy_p0_10_project_goals.json" if a.mode == "project"
                 else "autonomy_p0_10_goals.json")
        path = ROOT / "docs" / "reports" / _name
        path.write_text(json.dumps(out, ensure_ascii=False, indent=1),
                        encoding="utf-8")
        print(json.dumps({"mode": a.mode, "requested": a.goals, "done": done,
                          "failed": out["failed"],
                          "evidence_files": evidence_files,
                          "memory": out["memory"]}, ensure_ascii=True,
                         indent=1))
        if a.mode == "complex":
            # 有牙：done 数达标 + 每个目标都产出了多文件证据。
            expect = int(a.goals) * max(2, int(a.complex_files))
            return 0 if (done == int(a.goals)
                         and evidence_files >= expect) else 1
        return 0 if done == int(a.goals) else 1


if __name__ == "__main__":
    raise SystemExit(main())
