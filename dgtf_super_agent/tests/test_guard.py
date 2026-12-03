# -*- coding: utf-8 -*-
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))

from dgtf_engine.sa.guard import (  # noqa: E402
    extract_delegation, needs_resume, needs_turn_retry, remember_delegation)
from dgtf_super_agent.src.global_memory import GlobalMemory  # noqa: E402


class TestGuardTurnRetry(unittest.TestCase):
    def test_normal_turn(self):
        msgs = [{"seq": 1, "role": "user"},
                {"seq": 2, "role": "assistant"}]
        self.assertFalse(needs_turn_retry(msgs, True, False))

    def test_errored_turn(self):
        msgs = [{"seq": 1, "role": "user"},
                {"seq": 2, "role": "assistant"},
                {"seq": 3, "role": "user"}]
        self.assertTrue(needs_turn_retry(msgs, True, False))

    def test_running_turn(self):
        msgs = [{"seq": 1, "role": "user"}]
        self.assertFalse(needs_turn_retry(msgs, True, True))

    def test_not_was_running(self):
        msgs = [{"seq": 1, "role": "user"}]
        self.assertFalse(needs_turn_retry(msgs, False, False))

    def test_needs_resume(self):
        self.assertTrue(needs_resume([{"seq": 1, "role": "user"}], 0))
        self.assertFalse(needs_resume(
            [{"seq": 1, "role": "user"},
             {"seq": 2, "role": "assistant"}], 0))
        self.assertFalse(needs_resume([{"seq": 1, "role": "user"}], 1))

    def test_extract_delegation(self):
        msgs = [{"seq": 1, "role": "user",
                 "text": "来自 Super Agent 委派任务：计算4+4"},
                {"seq": 2, "role": "assistant", "text": "4 + 4 = 8"}]
        self.assertEqual(extract_delegation(msgs),
                         (1, "计算4+4", "4 + 4 = 8"))

    def test_remember_delegation(self):
        import tempfile
        root = Path(tempfile.mkdtemp())
        self.assertTrue(remember_delegation(root, "计算4+4", "4 + 4 = 8"))
        snap = GlobalMemory(root).snapshot()
        self.assertEqual(snap.get("items"), 1)


if __name__ == "__main__":
    unittest.main()
