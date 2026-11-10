# -*- coding: utf-8 -*-
import shutil
import tempfile
import unittest
from pathlib import Path

from dgtf_super_agent.src.adapters.v2_plane import V2PlaneBridge, V2StepExecutor
from dgtf_super_agent.src.contracts import AgentGoal, AgentStatus, GuardDecision, StepResult
from dgtf_super_agent.src.kernel import AgentKernel
from dgtf_super_agent.src.memory import JsonlMemory
from dgtf_super_agent.src.runtime import SimpleToolRegistry
from dgtf_super_agent.src.scheduler import AgentPlan, Budget
from dgtf_super_agent.src.contracts import ToolCall, ToolSpec


class FakeExecutor:
    def __init__(self, stop_at=None, fail_at=None):
        self.stop_at = stop_at
        self.fail_at = fail_at
        self.seen = []

    def execute(self, step, state):
        self.seen.append(step.step_id)
        if step.step_id == self.fail_at:
            return StepResult(step.step_id, False, errors=["boom"])
        return StepResult(step.step_id, True, summary="ok " + step.step_id,
                          evidence=[{"id": "e-" + step.step_id}],
                          stop=(step.step_id == self.stop_at))


class NoStopGuard:
    def check(self, step, result, state):
        return GuardDecision(allow=True, stop=False, carry=result.carry)


class TestKernel(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _kernel(self, ex, **kw):
        goal = AgentGoal(question="测试问题")
        plan = AgentPlan.four_phase(goal)
        return AgentKernel(ex, plan, guard=kw.pop("guard", NoStopGuard()),
                           memory=JsonlMemory(self.tmp / "mem.jsonl"),
                           checkpoint_path=self.tmp / "ckpt.json",
                           event_path=self.tmp / "events.jsonl", **kw)

    def test_full_four_phase(self):
        ex = FakeExecutor()
        state = self._kernel(ex).run()
        self.assertEqual(state.status, AgentStatus.DONE)
        self.assertEqual(ex.seen, ["0", "1", "both", "all"])
        self.assertEqual(len(state.outcomes), 4)

    def test_early_stop(self):
        ex = FakeExecutor(stop_at="1")
        state = self._kernel(ex).run()
        self.assertEqual(state.status, AgentStatus.DONE)
        self.assertEqual(ex.seen, ["0", "1"])

    def test_resume(self):
        ex = FakeExecutor()
        k = self._kernel(ex)
        # 先模拟只完成前两步的 checkpoint
        state = k.run()
        state.current_index = 2
        state.outcomes = state.outcomes[:2]
        state.status = AgentStatus.RUNNING
        state.save(self.tmp / "ckpt.json")
        ex2 = FakeExecutor()
        state2 = self._kernel(ex2).resume()
        self.assertEqual(ex2.seen, ["both", "all"])
        self.assertEqual(state2.status, AgentStatus.DONE)

    def test_budget_stop(self):
        ex = FakeExecutor()
        k = self._kernel(ex, budget=Budget(max_steps=2))
        state = k.run()
        self.assertEqual(state.status, AgentStatus.BLOCKED)
        self.assertTrue(state.stop_reason.startswith("budget:"))

    def test_tool_registry(self):
        reg = SimpleToolRegistry()
        reg.register(ToolSpec("add", "add"), lambda a=0, b=0: a + b)
        r = reg.call(ToolCall("add", {"a": 2, "b": 3}, "c1"))
        self.assertTrue(r.ok)
        self.assertEqual(r.output, 5)
        self.assertEqual(reg.audit[0]["tool"], "add")

    def test_adapter(self):
        d = V2PlaneBridge.describe()
        self.assertIn("mapping", d)
        adapter = V2StepExecutor(lambda step, state: {"ok": True, "summary": "x"})
        out = adapter.execute(AgentPlan.four_phase(AgentGoal("q")).steps[0], None)
        self.assertTrue(out.ok)


if __name__ == "__main__":
    unittest.main()
