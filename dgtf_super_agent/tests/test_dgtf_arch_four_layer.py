# -*- coding: utf-8 -*-
import json
import tempfile
from pathlib import Path
import unittest

from dgtf_engine.sa.arch.four_layer import (
    AgentPlan, AgentStatus, StatefulChainTeam, StepResult, TeamStateMachine)


class FixedExec:
    def __init__(self, answers=None, stop_at=None):
        self.answers = dict(answers or {})
        self.stop_at = stop_at
        self.calls = []

    def execute(self, step, state):
        self.calls.append(step.step_id)
        stop = self.stop_at == step.step_id
        return StepResult(step.step_id, True,
                          self.answers.get(step.step_id, "ok-" + step.step_id),
                          stop=stop)


def team(**kw):
    ex = {p: FixedExec() for p in ("0", "1", "both", "all")}
    return StatefulChainTeam(ex, **kw), ex


class TestFourLayer(unittest.TestCase):
    def test_route_subset_and_phase_plan(self):
        t, ex = team(route=["0", "1"])
        out = t.run("问题")
        self.assertEqual(out["total"]["status"], "done")
        self.assertEqual(out["chain_order"], ["0", "1"])
        self.assertEqual(out["total"]["answer"], "ok-1")
        self.assertIn("0", out["state_machine"]["executed"])

    def test_checkpoint_and_resume(self):
        root = Path(tempfile.mkdtemp())
        ckpt = root / "chain.json"
        t, _ = team(route=["0", "1", "both", "all"], max_steps=1,
                    rounds=2, checkpoint_path=ckpt)
        out = t.run("问题")
        self.assertTrue(ckpt.is_file())
        self.assertEqual(out["total"]["status"], "blocked")
        self.assertEqual(out["total"]["stop_reason"], "max_steps")
        t2, _ = team(route=["0", "1", "both", "all"], max_steps=8,
                     rounds=2, checkpoint_path=ckpt)
        out2 = t2.run("问题", resume=True)
        self.assertIn(out2["total"]["status"], ("done", "blocked"))
        self.assertTrue(out2["state_machine"]["executed"])

    def test_budget_stops(self):
        t, _ = team(route=["0", "1", "both", "all"], max_steps=1)
        out = t.run("问题")
        self.assertEqual(out["total"]["status"], "blocked")
        self.assertEqual(out["total"]["stop_reason"], "max_steps")

    def test_executor_stop_is_not_faked(self):
        ex = FixedExec(stop_at="0")
        t = StatefulChainTeam({"0": ex, "1": FixedExec(),
                               "both": FixedExec(), "all": FixedExec()},
                              route=["0", "1", "both", "all"])
        out = t.run("问题")
        self.assertEqual(out["total"]["stop_reason"], "executor_stop")

    def test_state_machine_skip_semantics(self):
        sm = TeamStateMachine(route=["0", "1", "both", "all"])
        self.assertEqual(sm.before("both").get("action"), "skip")
        sm.state["tension_seen"] = True
        self.assertEqual(sm.before("both").get("action"), "run")
        self.assertEqual(sm.before("all").get("action"), "skip")

    def test_state_roundtrip(self):
        plan = AgentPlan.four_phase(type("G", (), {"question": "q",
                                                  "answer_contract": {},
                                                  "mode": "agent",
                                                  "max_steps": 8})())
        self.assertEqual([s.step_id for s in plan.steps],
                         ["0", "1", "both", "all"])
        self.assertEqual(AgentStatus.RUNNING.value, "running")


if __name__ == "__main__":
    unittest.main()
