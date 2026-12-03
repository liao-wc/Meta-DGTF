# -*- coding: utf-8 -*-
"""缓存策略测试。"""
from __future__ import annotations

import unittest

from dgtf_engine.sa.cache_policy import (
    cache_report, observe_prefix, prefix_hash, stable_prompt)


class TestCachePolicy(unittest.TestCase):
    def test_stable_prefix_reuse(self):
        a = observe_prefix("system", "memory")
        b = observe_prefix("system", "memory")
        c = observe_prefix("system", "memory2")
        self.assertEqual(a["prefix_hash"], b["prefix_hash"])
        self.assertFalse(a["prefix_reused"])
        self.assertTrue(b["prefix_reused"])
        self.assertNotEqual(b["prefix_hash"], c["prefix_hash"])

    def test_stable_prompt_order(self):
        s = stable_prompt("S", "M", "TIME")
        self.assertTrue(s.startswith("S"))
        self.assertIn("M", s)
        self.assertTrue(s.endswith("TIME"))
        self.assertEqual(prefix_hash("S", "M"), prefix_hash("S", "M"))

    def test_report_contains_rate(self):
        r = cache_report()
        self.assertIn("hit_rate", r)
        self.assertIn("prefix_seen", r)
