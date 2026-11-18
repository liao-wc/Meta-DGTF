# -*- coding: utf-8 -*-
"""SA 自反馈强化学习 + 记忆层测试。"""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from dgtf_super_agent.src.dgtf_arch.dynamic_orchestrator import (
    DynamicOrchestrator)
from dgtf_super_agent.src.dgtf_arch.feedback_memory import FeedbackMemory


def _arch(task="读取 README 并总结", mode="native", status="pass",
          quality=None):
    eng_meta = {"orchestration_plan": {"mode": mode},
                "capability_class": "tools"}
    if quality is not None:
        eng_meta["native"] = {"quality": {"score": quality}}
    return {"task": task, "status": status, "answer": "答案摘要",
            "run_id": "r-test", "ms": 1200,
            "audit": {"status": "pass" if status == "pass" else "warn"},
            "publication": {"published": status == "pass"},
            "acceptance": {"status": "pass" if status == "pass" else "warn"},
            "engine": {"name": "dgtf_native", "backend": "remote",
                       "meta": eng_meta}}


class TestFeedbackMemory(unittest.TestCase):
    def test_episode_recall_and_q_update(self):
        with tempfile.TemporaryDirectory() as td:
            m = FeedbackMemory(td)
            for _ in range(3):
                m.record_arch(_arch())
            rec = m.recall("读取 README 并总结", k=3)
            q = m.q_table()
            st = q["q"]["tools|tools"] if "tools|tools" in q["q"] else None
        self.assertTrue(rec)
        self.assertEqual(rec[0]["mode"], "native")
        self.assertTrue(q.get("q"))

    def test_grpo_group_relative_reward(self):
        with tempfile.TemporaryDirectory() as td:
            m = FeedbackMemory(td)
            low = m.update_q("qa", "tools", "answer", 0.1)
            high = m.update_q("qa", "tools", "native", 1.0)
            q = m.q_table()
        self.assertGreater(high["last_adv"], low["last_adv"])
        self.assertIn("groups", q)
        self.assertGreaterEqual(q["q"]["qa|tools"]["native"]["group_n"], 2)

    def test_semantic_consolidation_and_memory_block(self):
        with tempfile.TemporaryDirectory() as td:
            m = FeedbackMemory(td)
            for _ in range(4):
                m.record_arch(_arch())
            sem = m.consolidate()
            block = m.memory_block("读取 README 并总结")
        self.assertTrue(sem.get("patterns"))
        self.assertIn("历史经验", block)

    def test_orchestrator_consumes_rl_recommendation(self):
        with tempfile.TemporaryDirectory() as td:
            m = FeedbackMemory(td)
            for _ in range(4):
                m.update_q("qa", "tools", "native", 1.0)
            orch = DynamicOrchestrator(None, td)
            plan = orch.optimize(
                {"mode": "answer", "layers": [], "task_class": "qa"},
                "今天状态如何", {"capability_class": "tools"})
        self.assertEqual(plan["mode"], "native")
        self.assertIn("feedback_rl", plan.get("source", ""))


class TestEMLBridge(unittest.TestCase):
    def test_run_outcome_enters_eml(self):
        with tempfile.TemporaryDirectory() as td:
            m = FeedbackMemory(td)
            m.record_arch(_arch())
            priors = m.eml_priors("读取 README 并总结", k=3)
            path = Path(td) / "dgtf_memory" / "native" / "memory.jsonl"
            exists = path.is_file()
        self.assertTrue(exists)
        self.assertTrue(priors)
        self.assertTrue(any("EML" in x for x in []) is False)


class TestFeedbackEnhancements(unittest.TestCase):
    def test_human_feedback_updates_q_and_receipt(self):
        with tempfile.TemporaryDirectory() as td:
            m = FeedbackMemory(td)
            arch = _arch()
            arch["run_id"] = "r-h"
            m.record_arch(arch)
            row = m.add_human_feedback(1.0, "好", run_id="r-h",
                                       source="human")
            q = m.q_table()
            stats = m.stats()
        self.assertEqual(row["rating"], 1.0)
        self.assertTrue(q.get("q"))
        self.assertEqual(stats.get("human_feedback"), 1)

    def test_failure_lesson_and_compact(self):
        with tempfile.TemporaryDirectory() as td:
            m = FeedbackMemory(td)
            arch = _arch(status="fail")
            arch["stop_reason"] = "audit_blocked"
            arch["run_id"] = "r-f"
            m.record_arch(arch)
            rec = m.recall("读取 README 并总结", k=1)
            out = m.compact()
            stats = m.stats()
        self.assertTrue(rec and rec[0].get("lesson"))
        self.assertIn("episodes", out)
        self.assertGreater(stats.get("episodes", 0), 0)

    def test_reward_uses_external_signoff(self):
        with tempfile.TemporaryDirectory() as td:
            m = FeedbackMemory(td)
            a = _arch()
            a["external"] = {"status": "pass"}
            b = _arch()
            b["external"] = {"status": "fail"}
        self.assertGreater(m.reward(a), m.reward(b))


class TestFeedbackListingAndUCB(unittest.TestCase):
    def test_list_runs_dedup_and_search(self):
        with tempfile.TemporaryDirectory() as td:
            m = FeedbackMemory(td)
            a = _arch(task="读取 README")
            a["run_id"] = "r-a"
            b = _arch(task="部署服务")
            b["run_id"] = "r-b"
            m.record_arch(a)
            m.record_arch(b)
            page = m.list_runs(query="README")
        self.assertEqual(page["total"], 1)
        self.assertEqual(page["items"][0]["run_id"], "r-a")

    def test_human_feedback_is_idempotent(self):
        with tempfile.TemporaryDirectory() as td:
            m = FeedbackMemory(td)
            a = _arch()
            a["run_id"] = "r-idem"
            m.record_arch(a)
            one = m.add_human_feedback(1.0, "好", run_id="r-idem")
            two = m.add_human_feedback(1.0, "好", run_id="r-idem")
            hc = m.human_count()
        self.assertEqual(one.get("rating"), two.get("rating"))
        self.assertEqual(hc, 1)

    def test_ucb_recommendation(self):
        with tempfile.TemporaryDirectory() as td:
            m = FeedbackMemory(td)
            for _ in range(4):
                m.update_q("qa", "tools", "native", 1.0)
            rec = m.recommend("今天状态如何", "tools", explore=True)
        self.assertEqual(rec.get("action"), "native")
        self.assertIn("ucb", rec)


class TestBackendLearning(unittest.TestCase):
    def test_backend_scores_and_preference(self):
        with tempfile.TemporaryDirectory() as td:
            m = FeedbackMemory(td)
            for i, backend in enumerate(("remote", "dsh", "dsh")):
                a = _arch(task="今天状态如何")
                a["run_id"] = "r-b-%d" % i
                a["engine"]["backend"] = backend
                a["status"] = "pass"
                m.record_arch(a)
            scores = m.backend_scores("qa")
            pref = m.prefer_backend("今天状态如何", "tools")
        self.assertTrue(scores)
        self.assertEqual(pref.get("backend"), "dsh")


class TestRunLibrary(unittest.TestCase):
    def test_run_json_is_listed_and_historical_feedback_works(self):
        with tempfile.TemporaryDirectory() as td:
            d = Path(td) / "dgtf_memory" / "super_agent_runs" / "sa-hist"
            d.mkdir(parents=True)
            (d / "run.json").write_text(__import__("json").dumps({
                "run_id": "sa-hist", "task": "读取 README", "status": "pass",
                "answer": "ok", "audit": {"status": "pass"},
                "publication": {"published": True},
                "acceptance": {"status": "pass"},
                "engine": {"name": "dgtf_native", "backend": "remote",
                           "meta": {"orchestration_plan": {"mode": "native"},
                                    "capability_class": "tools"}},
            }), encoding="utf-8")
            m = FeedbackMemory(td)
            page = m.list_runs(limit=10)
            row = m.add_human_feedback(1, "历史 run 反馈", run_id="sa-hist")
            after = m.list_runs(limit=10)
        self.assertEqual(page["total"], 1)
        self.assertEqual(page["items"][0]["run_id"], "sa-hist")
        self.assertEqual(row.get("rating"), 1)
        self.assertEqual(after["items"][0].get("human_rating"), 1)


if __name__ == "__main__":
    unittest.main()
