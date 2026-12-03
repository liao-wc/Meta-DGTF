# -*- coding: utf-8 -*-
"""上下文预算/稳定前缀测试。"""
from __future__ import annotations

import unittest

from dgtf_engine.sa.arch.context_policy import (
    compact_text, memory_budget, select_by_budget, stable_prefix)


class TestContextPolicy(unittest.TestCase):
    def test_stable_prefix_order(self):
        a = stable_prefix([("经验", "A"), ("模式", "B")])
        b = stable_prefix([("经验", "A"), ("模式", "B")])
        self.assertEqual(a, b)
        self.assertIn("【经验】", a)

    def test_budget_truncates(self):
        self.assertLessEqual(len(compact_text("x" * 500, 100)), 100)
        rows = [{"s": "a" * 80}, {"s": "b" * 80}, {"s": "c" * 80}]
        picked = select_by_budget(rows, lambda x: x["s"], 100)
        self.assertEqual(len(picked), 1)
        self.assertLessEqual(len(memory_budget([("t", "y" * 500)], 120)), 120)


if __name__ == "__main__":
    unittest.main()
