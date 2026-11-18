# -*- coding: utf-8 -*-
import unittest
from unittest import mock

from dgtf_super_agent.src.dgtf_arch import sa_core


class TestSACore(unittest.TestCase):
    def test_core_runs_in_process_four_layers(self):
        fake = {"total": {"status": "done",
                          "answer": "今天是 2026-11-18",
                          "steps": [{"step_id": "1", "ok": True,
                                     "summary": "研究完成"}]},
                "synthesis": {"answer": "今天是 2026-11-18"}}
        with mock.patch.object(sa_core, "_llm", return_value=object()), \
             mock.patch("dgtf_super_agent.src.autonomous.run_autonomous",
                        return_value=fake):
            out = sa_core.run_core(
                {"engine": "backend_chain",
                 "request": {"task": "今天日期是多少"},
                 "budget": {}}, {"autonomy": "full"})
        self.assertEqual(out["name"], "sa_core")
        self.assertTrue(out["ok"])
        self.assertIn("2026-11-18", out["answer"])
        self.assertEqual(out["meta"]["engine"], "sa_core")

    def test_answer_refusal_adjusts_to_tools(self):
        class FakeLLM:
            def chat(self, msgs, **kw):
                return {"content": "我无法读取时钟"}

        fake = {"total": {"status": "done",
                          "answer": "今天是 2026-11-18",
                          "steps": [{"step_id": "1", "ok": True,
                                     "summary": "工具读取完成"}]},
                "synthesis": {"answer": "今天是 2026-11-18"}}
        with mock.patch.object(sa_core, "_llm", return_value=FakeLLM()),              mock.patch("dgtf_super_agent.src.autonomous.run_autonomous",
                        return_value=fake):
            out = sa_core.run_core(
                {"capability_class": "answer",
                 "request": {"task": "今天日期是多少"}, "budget": {}},
                {"autonomy": "full"})
        self.assertTrue(out["ok"])
        self.assertIn("2026-11-18", out["answer"])


if __name__ == "__main__":
    unittest.main()
