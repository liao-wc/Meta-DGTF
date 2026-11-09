# -*- coding: utf-8 -*-
import json
import unittest

from meta_dgtf_agent.composer import OutputComposer
from meta_dgtf_agent.contracts import (AgentGoal, AgentStep, Phase,
                                       ToolSpec)
from meta_dgtf_agent.executors import (LLMStepExecutor,
                                       ToolStepExecutor,
                                       V2StandaloneExecutorAdapter)
from meta_dgtf_agent.kernel import AgentKernel
from meta_dgtf_agent.memory import NullMemory
from meta_dgtf_agent.runtime import SimpleToolRegistry
from meta_dgtf_agent.scheduler import AgentPlan


class FakeV2:
    def __init__(self):
        self.calls = []

    def execute(self, entry, rounds, ctx):
        self.calls.append((entry, rounds, ctx["question"]))
        return {"rendered": "v2-" + entry, "provenance": [{"id": "p1"}],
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
