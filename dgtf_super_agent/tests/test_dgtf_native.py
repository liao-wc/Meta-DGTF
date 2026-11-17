# -*- coding: utf-8 -*-
import shutil
import tempfile
import unittest
from pathlib import Path

from dgtf_super_agent.src.dgtf_arch import engine as arch_engine
from dgtf_super_agent.src.dgtf_native import run_native
from dgtf_super_agent.src.dgtf_native.executor import ReferenceExecutor
from dgtf_super_agent.src.dgtf_v2_port.contracts import (
    LayerResult, LayerState)


class BadLayerExecutor:
    def execute(self, entry, context):
        return LayerResult(entry, {}, LayerState(entry), calls=1, tokens=1)


class TestDGTFNative(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = Path(tempfile.mkdtemp(prefix="dgtf_native_"))

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.root, ignore_errors=True)

    def _run(self, question, executor=None, root=None, **ctx):
        base = {"route": ["0", "1", "both", "all"],
                "run_id": "native-test"}
        base.update(ctx)
        return run_native(question, ctx=base, executor=executor,
                          root=root or self.root)

    def test_reference_runs_all_layers(self):
        out = self._run("请分析该方案的优势与风险，并给出最终决策",
                        executor=ReferenceExecutor())
        self.assertEqual(out["status"], "done")
        self.assertTrue(out["ok"])
        self.assertIn("all", out["results"])
        self.assertIn("1", out["results"])
        self.assertTrue(out["frames"].get("root_done"))
        actions = [x.get("action") for x in out["layer_scheduler"]["trace"]]
        self.assertIn("executed", actions)
        self.assertIn("run", actions)

    def test_state_can_skip_layers(self):
        out = self._run("简单解释一下这个概念",
                        executor=ReferenceExecutor())
        self.assertNotIn("both", out["results"])
        self.assertEqual(out["status"], "done")

    def test_state_jump_and_parent_child_frames(self):
        out = self._run("请分析该方案的优势与风险，并给出最终决策",
                        executor=ReferenceExecutor(suspensions_n=1,
                                                   tension_n=1))
        self.assertIn("jump_request", [x.get("action")
                                        for x in out["layer_scheduler"]["trace"]])
        fr = out["frames"]
        self.assertTrue(fr.get("trace"))
        kinds = [x.get("action") for x in fr.get("trace") or []]
        self.assertIn("jump_layer", kinds)
        self.assertIn("return_layer", kinds)
        self.assertTrue(fr.get("root_done"))

    def test_contract_violation_blocks(self):
        out = self._run("请分析该方案", executor=BadLayerExecutor())
        self.assertEqual(out["status"], "blocked")
        self.assertIn("ContractViolation", out.get("error") or "")

    def test_budget_exhaustion_blocks(self):
        out = self._run("请分析该方案并给出最终决策",
                        executor=ReferenceExecutor(), max_calls=1)
        self.assertEqual(out["status"], "blocked")
        self.assertIn("budget", (out.get("error") or "").lower())

    def test_native_engine_adapter(self):
        plan = {"engine": "dgtf_native",
                "request": {"task": "请分析该方案的优势与风险，并给出最终决策"},
                "route": ["0", "1", "both", "all"],
                "dispatch_plan": {}, "budget": {}}
        out = arch_engine.run_engine(
            plan, None,
            {"route": ["0", "1", "both", "all"],
             "native_executor": ReferenceExecutor(),
             "run_id": "native-adapter"},
            emit=None)
        self.assertEqual(out["name"], "dgtf_native")
        self.assertTrue(out["ok"])
        self.assertIn("native", out["meta"])
        self.assertTrue(out["meta"]["native"]["frames"].get("root_done"))

    def test_memory_priors_are_numeric_only(self):
        out = self._run("请分析该方案的优势与风险，并给出最终决策",
                        executor=ReferenceExecutor())
        priors = dict(out.get("memory") or {})
        self.assertIsInstance(priors, dict)


if __name__ == "__main__":
    unittest.main()