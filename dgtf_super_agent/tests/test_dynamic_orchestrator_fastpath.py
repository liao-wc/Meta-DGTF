# -*- coding: utf-8 -*-
"""运行时规划快路径：简单任务不调规划模型；复杂任务计划缓存。"""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from dgtf_engine.sa.dynamic_orchestrator import (
    DynamicOrchestrator)


class CountingLLM:
    def __init__(self, reply):
        self.reply = reply
        self.calls = 0

    def chat(self, msgs, **kw):
        self.calls += 1
        return {"content": self.reply}


class TestPlannerFastPath(unittest.TestCase):
    def test_answer_skips_planner(self):
        llm = CountingLLM("{}")
        with tempfile.TemporaryDirectory() as td:
            plan = DynamicOrchestrator(llm, td).plan(
                "今天日期是多少", {}, "answer")
        self.assertEqual(llm.calls, 0)
        self.assertEqual(plan["mode"], "answer")
        self.assertIn("fast_path", plan["source"])

    def test_simple_read_skips_planner(self):
        llm = CountingLLM("{}")
        with tempfile.TemporaryDirectory() as td:
            plan = DynamicOrchestrator(llm, td).plan(
                "读取 README 第一行", {}, "tools")
        self.assertEqual(llm.calls, 0)
        self.assertEqual(plan["mode"], "fast_tool")

    def test_complex_plans_once_and_caches(self):
        llm = CountingLLM(
            '{"mode":"native","layers":["1","all"],"tools":[],'
            '"backends":[],"reason":"multi-file"}')
        with tempfile.TemporaryDirectory() as td:
            task = "实现多文件重构并运行测试 %s" % td
            orch = DynamicOrchestrator(llm, td)
            p1 = orch.plan(task, {}, "tools")
            p2 = orch.plan(task, {}, "tools")
        self.assertEqual(llm.calls, 1)
        self.assertEqual(p1["mode"], "native")
        self.assertIn("cache", p2["source"])


if __name__ == "__main__":
    unittest.main()
