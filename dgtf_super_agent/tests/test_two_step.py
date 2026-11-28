# -*- coding: utf-8 -*-
import unittest
from dgtf_super_agent.src.dgtf_arch.action_governor import _needs_followup


class TestTwoStep(unittest.TestCase):
    def test_replace_needs_followup(self):
        self.assertTrue(_needs_followup(
            "将 tmp/a.txt 里的 A 替换为 B，并确认", "file_read"))

    def test_pure_read_no_followup(self):
        self.assertFalse(_needs_followup("读取 a.txt 并解释", "file_read"))

    def test_write_tool_no_followup(self):
        self.assertFalse(_needs_followup(
            "将 a.txt 里的 A 替换为 B", "file_write"))


if __name__ == "__main__":
    unittest.main()