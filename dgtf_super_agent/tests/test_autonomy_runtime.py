# -*- coding: utf-8 -*-
import unittest

from dgtf_engine.sa.arch.autonomy_runtime import run_dynamic


class TestDynamicRuntime(unittest.TestCase):
    def test_jumps_from_refusal_to_tool(self):
        calls = []

        def runner(plan, registry, ctx, emit=None):
            calls.append(plan["engine"])
            if plan["engine"] == "backend_chain":
                return {"name": "backend_chain", "ok": True,
                        "answer": "我无法读取时钟", "stop_reason": "ok"}
            return {"name": "agent_loop", "ok": True,
                    "answer": "今天是 2026-11-18", "stop_reason": "ok"}

        out = run_dynamic({"engine": "backend_chain",
                           "request": {"task": "今天日期是多少"}},
                          None, {"autonomy": "full"}, runner=runner)
        self.assertTrue(out["ok"])
        self.assertIn("2026-11-18", out["answer"])
        self.assertEqual(out["jumped_from"], "backend_chain")
        self.assertIn("agent_loop", calls)

    def test_no_jump_if_goal_met(self):
        calls = []

        def runner(plan, registry, ctx, emit=None):
            calls.append(plan["engine"])
            return {"name": plan["engine"], "ok": True,
                    "answer": "完成", "stop_reason": "ok"}

        out = run_dynamic({"engine": "backend_chain",
                           "request": {"task": "你好"}},
                          None, {"autonomy": "full"}, runner=runner)
        self.assertTrue(out["ok"])
        self.assertEqual(calls, ["backend_chain"])

    def test_budget_stops(self):
        calls = []

        def runner(plan, registry, ctx, emit=None):
            calls.append(plan["engine"])
            return {"name": plan["engine"], "ok": False,
                    "answer": "", "stop_reason": "failed"}

        out = run_dynamic({"engine": "agent_loop",
                           "request": {"task": "读取文件"}},
                          None, {"autonomy": "full"}, runner=runner,
                          max_jumps=2)
        self.assertFalse(out["ok"])
        self.assertLessEqual(len(calls), 3)
        self.assertEqual(len(out["dynamic_jumps"]), len(calls))


if __name__ == "__main__":
    unittest.main()
