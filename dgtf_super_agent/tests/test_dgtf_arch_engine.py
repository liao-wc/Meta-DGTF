# -*- coding: utf-8 -*-
import unittest
from unittest import mock

from dgtf_super_agent.src import backend_dispatch as bd
from dgtf_super_agent.src.dgtf_arch import engine as engine_mod
from dgtf_super_agent.src.executor_port import StepResult


class TestAgentLoopEngine(unittest.TestCase):
    def test_lane_mapping_from_raw(self):
        raw = {
            "total": {
                "answer": "四层答案", "status": "done",
                "steps": [
                    {"step_id": "0", "ok": True, "summary": "观察"},
                    {"step_id": "1", "ok": True, "summary": "研究"},
                    {"step_id": "both", "ok": True, "summary": "对撞"},
                    {"step_id": "all", "ok": True, "summary": "元"},
                ],
                "evidence": [{"tool": "read_file", "output": "x"}],
            },
            "synthesis": {"executed": ["0", "1", "both", "all"],
                          "answer": "四层答案"},
        }
        st = StepResult(True, True, "remote done", "四层答案", raw=raw)
        plan = {"request": {"task": "工具任务", "root": "."},
                "route": ["0", "1", "both", "all"],
                "dispatch_plan": {"chain": ["remote"], "chosen": "remote"},
                "budget": {"max_steps": 4, "max_tool_steps": 4,
                           "max_wall_s": 30}}
        with mock.patch("dgtf_super_agent.src.executor_port.RemoteExecutor.run",
                        return_value=st):
            res = engine_mod.AgentLoopEngine(bd.BackendRegistry()).run(
                plan, {"root": "."})
        self.assertTrue(res["ok"])
        self.assertEqual(res["answer"], "四层答案")
        self.assertEqual(sorted(res["lanes"]), ["0", "1", "all", "both"])
        self.assertEqual(res["evidence"][0]["tool"], "read_file")
        self.assertEqual(res["backend"], "remote")

    def test_failure_is_reported_not_faked(self):
        st = StepResult(False, False, "remote blocked", "", raw={})
        plan = {"request": {"task": "任务", "root": "."},
                "route": ["1"], "dispatch_plan": {"chain": ["remote"]},
                "budget": {"max_steps": 2, "max_tool_steps": 2,
                           "max_wall_s": 10}}
        with mock.patch("dgtf_super_agent.src.executor_port.RemoteExecutor.run",
                        return_value=st):
            res = engine_mod.AgentLoopEngine(bd.BackendRegistry()).run(
                plan, {"root": "."})
        self.assertFalse(res["ok"])
        self.assertEqual(res["answer"], "")


if __name__ == "__main__":
    unittest.main()
