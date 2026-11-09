# -*- coding: utf-8 -*-
import tempfile
import unittest
from pathlib import Path

from meta_dgtf_agent.runtime import DryRunExecutor
from meta_dgtf_agent.service import AgentService
from meta_dgtf_agent.team import (AgentTeam, HierarchicalTeam, V1ChainTeam,
                                 phase_plan)


class TestTeam(unittest.TestCase):
    def test_parallel_agents(self):
        root = Path(tempfile.mkdtemp())
        agents = [
            ("a", AgentService(DryRunExecutor(), state_dir=root / "a")),
            ("b", AgentService(DryRunExecutor(), state_dir=root / "b")),
        ]
        out = AgentTeam(agents, max_workers=2).run("团队并行测试")
        self.assertEqual(out["schema"], "meta_dgtf_agent.team.v1")
        self.assertEqual(out["n"], 2)
        self.assertEqual(out["done"], 2)
        self.assertEqual(out["failed"], 0)
        for name in ("a", "b"):
            self.assertEqual(out["agents"][name]["report"]["status"], "done")

    def test_v1_chain_team(self):
        calls = []
        carries = []

        class Rec:
            def __init__(self, name):
                self.name = name

            def execute(self, step, state):
                from meta_dgtf_agent.contracts import StepResult
                calls.append(step.step_id)
                carries.append(list(getattr(state, "carry", []) or []))
                return StepResult(step.step_id, True, summary="layer-" + step.step_id,
                                  carry=["after-" + step.step_id])

        execs = {p: Rec(p) for p in ("0", "1", "both", "all")}
        out = V1ChainTeam(execs, state_dir=Path(tempfile.mkdtemp())).run("V1链测试")
        self.assertEqual(out["schema"], "meta_dgtf_agent.v1_chain_team.v1")
        self.assertTrue(out["total"]["status"] == "done")
        self.assertEqual([s["step_id"] for s in out["total"]["steps"]],
                         ["0", "1", "both", "all"])
        self.assertEqual(calls, ["0", "1", "both", "all"])
        self.assertEqual(out["chain_order"], ["0", "1", "both", "all"])
        self.assertEqual(set(out["phase_results"].keys()), {"0", "1", "both", "all"})
        # 上一层 carry 进入下一层
        self.assertIn("after-0", carries[1])

    def test_hierarchical_team(self):
        root = Path(tempfile.mkdtemp())
        execs = {p: DryRunExecutor() for p in ("0", "1", "both", "all")}
        team = HierarchicalTeam.create(execs, DryRunExecutor(), root)
        out = team.run("四子 Agent 测试")
        self.assertEqual(out["schema"], "meta_dgtf_agent.hierarchical.v1")
        self.assertTrue(out["total_done"])
        self.assertEqual(out["total_steps"], ["0", "1", "both", "all"])
        self.assertEqual(out["phase_done"], 4)
        self.assertEqual(out["phase_failed"], 0)
        for p in ("0", "1", "both", "all"):
            self.assertEqual(out["phases"][p]["status"], "done")
            self.assertEqual(len(out["phases"][p]["steps"]), 1)


if __name__ == "__main__":
    unittest.main()
