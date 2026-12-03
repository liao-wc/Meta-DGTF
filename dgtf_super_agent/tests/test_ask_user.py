# -*- coding: utf-8 -*-
import tempfile
import threading
import time
import unittest

from dgtf_super_agent.src.autonomous import AutonomousPhaseExecutor


class T:
    root = "."
    permission = "workspace-write"
    def specs(self):
        return []


class TestAskUser(unittest.TestCase):
    def _exec(self, td):
        return AutonomousPhaseExecutor(None, type("TT", (T,), {"root": td})(),
                                       "提问测试", lambda ev: None,
                                       profile="standard")

    def test_answered(self):
        with tempfile.TemporaryDirectory() as td:
            from dgtf_engine.sa.autonomy.human_channel import HumanChannel
            hc = HumanChannel(td)

            def _answer():
                for _ in range(30):
                    rows = hc.pending()
                    if rows:
                        hc.answer(rows[0]["qid"], "选 B", "test")
                        return
                    time.sleep(0.05)
            threading.Thread(target=_answer, daemon=True).start()
            ex = self._exec(td)
            out = ex._ask_user({"question": "选 A 还是 B？", "timeout_seconds": 3})
            self.assertTrue(out.get("ok"))
            self.assertIn("选 B", out.get("output") or "")

    def test_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            from dgtf_engine.sa.autonomy.human_channel import HumanChannel
            hc = HumanChannel(td)

            def _reject():
                for _ in range(30):
                    rows = hc.pending()
                    if rows:
                        hc.reject(rows[0]["qid"], "test")
                        return
                    time.sleep(0.05)
            threading.Thread(target=_reject, daemon=True).start()
            ex = self._exec(td)
            out = ex._ask_user({"question": "确认？", "timeout_seconds": 3})
            self.assertFalse(out.get("ok"))
            self.assertEqual(out.get("error"), "question_rejected")

    def test_timeout(self):
        with tempfile.TemporaryDirectory() as td:
            ex = self._exec(td)
            out = ex._ask_user({"question": "没人回答", "timeout_seconds": 1})
            self.assertFalse(out.get("ok"))
            self.assertEqual(out.get("error"), "question_timeout")

    def test_tool_surface(self):
        ex = self._exec(".")
        names = [x["function"]["name"] for x in ex._tool_list("1")]
        self.assertIn("ask_user", names)
        fast = AutonomousPhaseExecutor(None, T(), "x", lambda ev: None,
                                       profile="fast")
        fnames = [x["function"]["name"] for x in fast._tool_list("1")]
        self.assertNotIn("ask_user", fnames)


if __name__ == "__main__":
    unittest.main()
