# -*- coding: utf-8 -*-
import json
import unittest
from pathlib import Path

from dgtf_super_agent.src.approvals import ApprovalStore
from dgtf_super_agent.src.composer import OutputComposer
from dgtf_super_agent.src.contracts import (AgentGoal, AgentStatus, AgentStep,
                                       Phase, ToolSpec)
from dgtf_super_agent.src.executors import (LLMStepExecutor,
                                       ToolStepExecutor,
                                       V2StandaloneExecutorAdapter)
from dgtf_super_agent.src.kernel import AgentKernel
from dgtf_super_agent.src.memory import NullMemory
from dgtf_super_agent.src.runtime import SimpleToolRegistry
from dgtf_super_agent.src.scheduler import AgentPlan


class FakeV2:
    def __init__(self):
        self.calls = []

    def execute(self, entry, rounds, ctx):
        self.calls.append((entry, rounds, ctx["question"]))
        return {"rendered": "v2-" + entry, "provenance": [{"id": "p1"}],
                "candidates": [{"id": "c1"}], "suspensions": ["u1"],
                "threads": ["t1"], "actions": ["a1"],
                "stop_reason": "", "self_check": {"carry": ["c1"]}}


class FakeLLM:
    def complete(self, system, user, json_mode=True):
        return json.dumps({"summary": "llm-ok", "evidence": [{"id": "e"}],
                           "carry": ["next"], "stop": False})


class TestExecutors(unittest.TestCase):
    def _step(self, sid="0"):
        return AgentStep(sid, Phase(sid), "t", "i")

    def test_v2_adapter(self):
        fake = FakeV2()
        ad = V2StandaloneExecutorAdapter(fake, {"0": 2})
        state = AgentKernel(None, AgentPlan.four_phase(AgentGoal("q")))
        # 仅构造 state，不 run
        st = state._new_state()
        out = ad.execute(self._step("0"), st)
        self.assertTrue(out.ok)
        self.assertEqual(out.summary, "v2-0")
        self.assertEqual(fake.calls[0], ("0", 2, "q"))
        self.assertEqual(out.carry, ["c1"])
        self.assertEqual(out.data["candidates"][0]["id"], "c1")
        self.assertEqual(out.data["threads"], ["t1"])

    def test_llm_executor(self):
        out = LLMStepExecutor(FakeLLM()).execute(
            self._step("1"), AgentKernel(None, AgentPlan.four_phase(AgentGoal("q")))._new_state())
        self.assertTrue(out.ok)
        self.assertEqual(out.summary, "llm-ok")
        self.assertEqual(out.carry, ["next"])

    def test_tool_executor(self):
        reg = SimpleToolRegistry()
        reg.register(ToolSpec("echo", "echo"), lambda x="": "E:" + x)
        ok = ToolStepExecutor(reg, "echo", lambda step, state: {"x": "a"}).execute(
            self._step("0"), None)
        self.assertTrue(ok.ok)
        self.assertEqual(ok.summary, "E:a")
        blocked = ToolStepExecutor(reg, "echo", dangerous=True).execute(
            self._step("0"), None)
        self.assertFalse(blocked.ok)
        self.assertTrue(blocked.stop)
        self.assertEqual(blocked.errors, ["approval_required"])

    def test_approval_gate(self):
        reg = SimpleToolRegistry()
        reg.register(ToolSpec("rm", "danger"), lambda path="": "DEL:" + path)
        store = ApprovalStore()
        ex = ToolStepExecutor(reg, "rm", lambda step, state: {"path": "x"},
                              dangerous=True, approvals=store)
        first = ex.execute(self._step("0"), None)
        self.assertFalse(first.ok)
        self.assertTrue(first.stop)
        self.assertTrue(first.data["approval_id"])
        recs = store.list("pending")
        self.assertEqual(len(recs), 1)
        store.decide(recs[0]["id"], True, "ok")
        second = ex.execute(self._step("0"), None)
        self.assertTrue(second.ok)

    def test_kernel_blocked_on_approval(self):
        class Blocked:
            def execute(self, step, state):
                from dgtf_super_agent.src.contracts import StepResult
                return StepResult(step.step_id, False, stop=True,
                                  errors=["approval_required"],
                                  data={"requires_approval": True,
                                        "approval_id": "ap-1"})
        class Pass:
            def execute(self, step, state):
                from dgtf_super_agent.src.contracts import StepResult
                return StepResult(step.step_id, True, summary="pass")
        import tempfile
        goal = AgentGoal(question="审批测试")
        plan = AgentPlan.four_phase(goal)
        ck = Path(tempfile.mkdtemp()) / "ck.json"
        k = AgentKernel(Blocked(), plan, checkpoint_path=ck)
        st = k.run()
        self.assertEqual(st.status, AgentStatus.BLOCKED)
        self.assertEqual(st.stop_reason, "approval_required")
        k2 = AgentKernel(Pass(), plan, checkpoint_path=ck)
        st2 = k2.resume()
        self.assertEqual(st2.status, AgentStatus.DONE)

    def test_composer(self):
        k = AgentKernel(None, AgentPlan.four_phase(AgentGoal("q")),
                        memory=NullMemory())
        # 不执行，手工状态
        st = k._new_state()
        md = OutputComposer().render_markdown(st)
        self.assertIn("Meta-DGTF-Agent 报告", md)
        js = json.loads(OutputComposer().render_json(st))
        self.assertEqual(js["goal"], "q")


if __name__ == "__main__":
    unittest.main()
