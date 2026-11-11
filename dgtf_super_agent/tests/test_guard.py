# -*- coding: utf-8 -*-
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))

from dgtf_super_agent.src.guard import needs_turn_retry  # noqa: E402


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


if __name__ == "__main__":
    unittest.main()
