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
            res = engine_mod.DGTFNativeEngine(bd.BackendRegistry(), intent="agent_loop").run(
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
            res = engine_mod.DGTFNativeEngine(bd.BackendRegistry(), intent="agent_loop").run(
                plan, {"root": "."})
        self.assertFalse(res["ok"])
        self.assertEqual(res["answer"], "")


class TestAdapterSet(unittest.TestCase):
    def test_only_three_adapters_registered(self):
        from dgtf_super_agent.src.dgtf_arch import contracts
        self.assertEqual(tuple(contracts.ADAPTER_NAMES),
                         ("dgtf_native", "kernel_engine", "dry"))

    def test_legacy_names_are_native_intents(self):
        reg = bd.BackendRegistry()
        native = engine_mod._make("backend_chain", reg)
        self.assertEqual(type(native).__name__, "DGTFNativeEngine")
        self.assertEqual(native.intent, "backend_chain")
        tool = engine_mod._make("agent_loop", reg)
        self.assertEqual(tool.intent, "agent_loop")
        kernel = engine_mod._make("dgtf_engine", reg)
        self.assertEqual(type(kernel).__name__, "KernelEngine")
        dry = engine_mod._make("dry", reg)
        self.assertEqual(type(dry).__name__, "DryEngine")


class TestAdapterRouting(unittest.TestCase):
    def test_backend_chain_intent_uses_dgtf_native(self):
        reg = bd.BackendRegistry()
        plan = {"request": {"task": "你好", "root": "."},
                "engine": "backend_chain",
                "dispatch_plan": {"chain": ["remote"], "chosen": "remote"},
                "budget": {}}
        fake = engine_mod.engine_result("dgtf_native", ok=True,
                                        answer="hi", backend="remote")
        with mock.patch.object(engine_mod, "_run_backend_chain",
                               return_value=fake) as fn:
            res = engine_mod.run_engine(plan, reg, {"root": "."})
        self.assertTrue(res["ok"])
        self.assertEqual(res["meta"]["engine_intent"], "backend_chain")
        self.assertEqual(res["name"], "dgtf_native")
        fn.assert_called_once()

    def test_dgtf_engine_intent_uses_kernel(self):
        reg = bd.BackendRegistry()
        plan = {"request": {"task": "研究", "root": "."},
                "engine": "dgtf_engine",
                "dispatch_plan": {"chain": ["remote"], "chosen": "remote"},
                "budget": {}}
        fake = engine_mod.engine_result("kernel_engine", ok=True,
                                        answer="k", backend="kernel_engine")
        with mock.patch.object(engine_mod.KernelEngine, "run",
                               return_value=fake) as fn:
            res = engine_mod.run_engine(plan, reg, {"root": "."})
        self.assertTrue(res["ok"])
        self.assertEqual(res["name"], "kernel_engine")
        self.assertEqual(res["meta"]["engine_intent"], "dgtf_engine")
        fn.assert_called_once()


if __name__ == "__main__":
    unittest.main()
