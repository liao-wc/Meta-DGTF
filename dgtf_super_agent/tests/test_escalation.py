# -*- coding: utf-8 -*-
import unittest

from dgtf_engine.sa.arch import escalation


class TestEscalation(unittest.TestCase):
    def test_escalates_refusal_in_full_mode(self):
        res = {"name": "backend_chain", "ok": True, "answer": "我无法读取时钟"}
        self.assertTrue(escalation.should_escalate(
            res, "今天日期是多少", {"autonomy": "full"}))
        self.assertFalse(escalation.should_escalate(
            res, "今天日期是多少", {"autonomy": "off"}))

    def test_no_escalate_already_tool_engine(self):
        res = {"name": "agent_loop", "ok": True, "answer": "2026-11-18"}
        self.assertFalse(escalation.should_escalate(
            res, "今天日期是多少", {"autonomy": "full"}))

    def test_escalated_plan_uses_tool_route(self):
        p = escalation.escalated_plan({"engine": "backend_chain",
                                       "request": {"task": "读取文件"}})
        self.assertEqual(p["engine"], "agent_loop")
        self.assertIn("0", p["route"])
        ctx = escalation.escalated_ctx({"permission": "read-only"})
        self.assertEqual(ctx["permission"], "workspace-write")
        self.assertEqual(ctx["autonomy"], "full")


if __name__ == "__main__":
    unittest.main()
