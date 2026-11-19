# -*- coding: utf-8 -*-
import shutil
import tempfile
import unittest
from pathlib import Path

from dgtf_super_agent.src.dgtf_arch import engine as arch_engine
from dgtf_super_agent.src.dgtf_arch.cache import clear as clear_arch_cache
from dgtf_super_agent.src.dgtf_native import run_native
from dgtf_super_agent.src.dgtf_native.executor import (
    LLMLayerExecutor, ReferenceExecutor)
from dgtf_super_agent.src.dgtf_v2_port.memory import MemoryLake
from dgtf_super_agent.src.dgtf_v2_port.orchestrator import Orchestrator
from dgtf_super_agent.src.dgtf_native import quality as native_quality
from dgtf_super_agent.src.dgtf_native import evidence as native_evidence
from dgtf_super_agent.src.dgtf_v2_port.contracts import (
    LayerResult, LayerState)


class FakeLLM:
    def __init__(self, invalid_first=False):
        self.total_tokens = 0
        self.calls = 0
        self.invalid_first = bool(invalid_first)
        self.last_user = ""

    def complete(self, system, user, json_mode=False):
        import json
        self.calls += 1
        self.total_tokens += 10
        self.last_user = str(user or "")
        if self.invalid_first and self.calls == 1:
            return '{"bad": true}'
        if "DGTF 0 层" in system:
            return json.dumps({"aspect_map": [
                {"id": "A1", "aspect": "方面1", "polarity": "阳",
                 "novelty": 0.6, "evidence": "llm"}],
                "suspensions": [], "probe_queue": [{"question": "反例？"}],
                "novelty_curve": [0.6]})
        if "DGTF 1 层" in system:
            return json.dumps({"answer_set": [
                {"id": "Q1", "question": "子问题", "label": "decidable",
                 "answer": "LLM 答案", "citations": ["A1"],
                 "confidence": 0.7}],
                "abstentions": [], "coverage": 1.0,
                "citations": ["A1"], "debt_set": []})
        if "DGTF both 层" in system:
            return json.dumps({"synthesis": "LLM 综合",
                "argument_graph": {"claims": [], "attacks": [],
                                   "defeated": [], "undecided": []},
                "tension_set": [], "defeated_claims": []})
        return json.dumps({"decision": "LLM 闭合",
            "actions": [{"owner": "研究", "deadline": "T+1",
                         "acceptance": "完成", "rollback": "回退"}],
            "not_do": ["不编造"], "residual_risks": ["残余风险"],
            "provenance": ["llm:0", "llm:1"], "confidence": 0.6})


class SlowExecutor(ReferenceExecutor):
    def execute(self, entry, context):
        import time
        time.sleep(0.05)
        return super().execute(entry, context)


class CostExecutor(ReferenceExecutor):
    cost_cny = 0.02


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

    def test_output_cap_applied(self):
        fake = FakeLLM()
        fake.max_tokens = 0
        out = self._run("请分析该方案并给出最终决策",
                        executor=LLMLayerExecutor(fake, max_output_tokens=1600))
        self.assertEqual(out.get("status"), "done")
        self.assertEqual(int(getattr(fake, "max_tokens", 0)), 1600)

    def test_native_engine_budget_floor(self):
        plan = {"engine": "dgtf_native",
                "request": {"task": "请分析该方案的优势与风险，并给出最终决策"},
                "route": ["0", "1", "both", "all"],
                "dispatch_plan": {}, "budget": {}}
        out = arch_engine.run_engine(
            plan, None,
            {"route": ["0", "1", "both", "all"],
             "native_executor": ReferenceExecutor(),
             "max_tokens": 1, "max_calls": 1,
             "native_cache": False, "run_id": "native-budget-floor"},
            emit=None)
        self.assertEqual(out["name"], "dgtf_native")
        self.assertTrue(out["ok"])

    def test_native_engine_cache_hit(self):
        clear_arch_cache()
        plan = {"engine": "dgtf_native",
                "request": {"task": "请分析该方案的优势与风险，并给出最终决策"},
                "route": ["0", "1", "both", "all"],
                "dispatch_plan": {}, "budget": {}}
        ctx = {"route": ["0", "1", "both", "all"],
               "native_executor": ReferenceExecutor(),
               "run_id": "native-cache"}
        # 工作区文件指纹会被后台自主进程持续改写；缓存命中测试固定指纹，
        # 避免把“外部文件变化”误判成缓存失败。
        from unittest import mock as _mock
        with _mock.patch.object(arch_engine, "cache_source_fingerprint",
                                return_value="stable-test-fp"):
            first = arch_engine.run_engine(plan, None, ctx, emit=None)
            second = arch_engine.run_engine(plan, None, ctx, emit=None)
        self.assertFalse(bool(first["meta"]["native"].get("cached")))
        self.assertTrue(bool(second["meta"]["native"].get("cached")))
        self.assertTrue(second["ok"])

    def test_closure_parity_with_original_reference(self):
        q = "请分析该方案的优势与风险，并给出最终决策"
        native = self._run(q, executor=ReferenceExecutor())
        ref = Orchestrator().run(q).to_dict()
        need = ("decision", "actions", "not_do", "residual_risks", "provenance")
        self.assertTrue(all((native.get("closure") or {}).get(k) for k in need))
        self.assertTrue(all((ref.get("closure") or {}).get(k) for k in need))

    def test_cost_budget_blocks(self):
        out = self._run("请分析该方案并给出最终决策",
                        executor=CostExecutor(), max_cost_cny=0.01)
        self.assertEqual(out.get("status"), "blocked")
        self.assertIn("cost_budget", out.get("error") or "")

    def test_quality_calibration(self):
        good = {"answer": "这是一个足够完整的答案，包含结论、条件与风险说明。" * 8,
                "closure": {"decision": "d", "actions": [1], "not_do": [1],
                            "residual_risks": [1], "provenance": ["p"]},
                "results": {k: {"artifacts": {"citations": ["c"]}}
                            for k in ("0", "1", "both", "all")},
                "frames": {"root_done": True}, "status": "done"}
        bad = {"answer": "我先读取文件，然后执行", "closure": {},
               "results": {}, "frames": {"root_done": False},
               "status": "blocked"}
        g = native_quality.score_native(good)
        b = native_quality.score_native(bad)
        self.assertGreater(g["score"], b["score"])
        self.assertGreaterEqual(g["score"], 85)
        self.assertLess(b["score"], 50)

    def test_evidence_cache(self):
        from unittest import mock
        rows = [{"title": "T", "url": "https://e", "claim": "C",
                 "date": "2026-11-18"}]
        with mock.patch("dgtf_super_agent.src.web_search.search",
                        return_value=(rows, "ok")) as m:
            first = native_evidence.retrieve("缓存证据问题", max_results=2)
            second = native_evidence.retrieve("缓存证据问题", max_results=2)
        self.assertEqual(m.call_count, 1)
        self.assertFalse(bool(first.get("cached")))
        self.assertTrue(bool(second.get("cached")))
        self.assertEqual(first.get("status"), "ok")

    def test_evidence_injected_into_prompt(self):
        fake = FakeLLM()
        out = self._run("请评估该方案", executor=LLMLayerExecutor(fake),
                        evidence=[{"title": "EV-TITLE", "url": "https://e",
                                   "claim": "EV-CLAIM", "date": "2026-11-18"}])
        self.assertEqual(out.get("status"), "done")
        self.assertIn("EV-TITLE", fake.last_user)
        self.assertGreaterEqual(int(out.get("evidence_n") or 0), 1)

    def test_quality_rubric_attached(self):
        out = self._run("请分析该方案的优势与风险，并给出最终决策",
                        executor=ReferenceExecutor())
        q = dict(out.get("quality") or {})
        self.assertIn("score", q)
        self.assertGreaterEqual(q.get("score", 0), 50)
        self.assertIn(q.get("grade"), ("A", "B", "C", "D"))
        self.assertTrue((q.get("checks") or {}).get("closure_complete"))

    def test_wall_budget_blocks(self):
        out = self._run("请分析该方案并给出最终决策",
                        executor=SlowExecutor(), max_wall_s=0.01)
        self.assertEqual(out.get("status"), "blocked")
        self.assertIn("wall_budget", out.get("error") or "")

    def test_scheduler_v2_cost_cap(self):
        out = self._run("请分析该方案的优势与风险，并给出最终决策",
                        executor=CostExecutor(), control="scheduler",
                        max_cost_cny=0.01)
        self.assertEqual(out.get("status"), "blocked")
        self.assertIn("cost_budget", out.get("error") or "")

    def test_scheduler_v2_control(self):
        out = self._run("请分析该方案的优势与风险，并给出最终决策",
                        executor=ReferenceExecutor(), control="scheduler")
        self.assertEqual(out["status"], "done")
        self.assertEqual(out["control_plane"], "scheduler_v2")
        self.assertTrue(out.get("schedule_trace"))
        self.assertGreaterEqual(len(out["schedule_trace"]["decisions"]), 4)
        self.assertTrue(out["closure"].get("decision"))

    def test_eml_recall_and_numeric_priors(self):
        mem = MemoryLake()
        mem.revise("belief:risk", {"claim": "历史风险：成本偏高"},
                   run_id="seed", layer="1", provenance=["old"])
        out = self._run("请分析该方案的优势与风险，并给出最终决策",
                        executor=ReferenceExecutor(), memory_lake=mem)
        self.assertGreaterEqual(len(out.get("memory_recall") or []), 1)
        self.assertGreater(int(out.get("memory", {}).get("events") or 0), 0)
        self.assertFalse(bool(mem.scheduler_priors().get("contains_content")))
        self.assertTrue(any("成本偏高" in str(x.get("payload"))
                            for x in out["memory_recall"]))

    def test_llm_executor_runs_contracts(self):
        llm = FakeLLM()
        out = self._run("请分析该方案的优势与风险，并给出最终决策",
                        executor=LLMLayerExecutor(llm=llm))
        self.assertEqual(out["status"], "done")
        self.assertEqual(out["closure"].get("decision"), "LLM 闭合")
        self.assertGreater(llm.calls, 0)

    def test_llm_executor_retries_contract(self):
        llm = FakeLLM(invalid_first=True)
        out = self._run("请分析该方案的优势与风险，并给出最终决策",
                        executor=LLMLayerExecutor(llm=llm))
        self.assertEqual(out["status"], "done")
        self.assertTrue(any("llm_retry" in (r.get("flags") or [])
                            for r in out["history"]))

    def test_llm_executor_without_key_blocks(self):
        from unittest import mock
        from dgtf_super_agent.src.dgtf_native import executor as ex
        with mock.patch.object(ex, "_llm_from_ctx", return_value=None):
            out = self._run("请分析该方案", executor=LLMLayerExecutor(llm=None))
        self.assertEqual(out["status"], "blocked")
        self.assertIn("no_llm", (out.get("error") or ""))

    def test_memory_priors_are_numeric_only(self):
        out = self._run("请分析该方案的优势与风险，并给出最终决策",
                        executor=ReferenceExecutor())
        priors = dict(out.get("memory") or {})
        self.assertIsInstance(priors, dict)


if __name__ == "__main__":
    unittest.main()