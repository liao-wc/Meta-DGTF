# -*- coding: utf-8 -*-
"""行动运行时测试：规则/LLM/兜底/联动/trace。"""
from __future__ import annotations

import json
import tempfile
import unittest
from types import SimpleNamespace

from dgtf_super_agent.src.dgtf_arch.action_runtime import ActionRuntime


class _FakeLLM:
    def __init__(self, calls):
        self.calls = calls.__iter__()

    def chat(self, messages, **kwargs):
        return SimpleNamespace(content="", tool_calls=list(next(self.calls)))


def _call(name, args):
    return SimpleNamespace(function=SimpleNamespace(
        name=name, arguments=json.dumps(args)))


class TestActionRuntime(unittest.TestCase):
    def test_rule_exact_no_llm(self):
        with tempfile.TemporaryDirectory() as td:
            rt = ActionRuntime(td, llm=None)
            out = rt.run("打开SA面板", mode="auto")
            trace_id = out["trace_id"]
            trace = rt.get_trace(trace_id)
        self.assertTrue(out["ok"])
        self.assertEqual(out["source"], "rule")
        self.assertEqual(out["actions"][0]["target"], "view-agent")
        self.assertEqual(trace["selected"], "rule")

    def test_llm_fuzzy(self):
        with tempfile.TemporaryDirectory() as td:
            llm = _FakeLLM([[_call("open_sheet", {"target": "view-agent"})]])
            rt = ActionRuntime(td, llm=llm)
            out = rt.run("帮我把工作区切到SA面板那边", mode="auto")
        self.assertTrue(out["ok"])
        self.assertEqual(out["source"], "llm")

    def test_rule_fallback_when_llm_fails(self):
        class Bad:
            def chat(self, *a, **k):
                raise RuntimeError("no api")
        with tempfile.TemporaryDirectory() as td:
            rt = ActionRuntime(td, llm=Bad())
            out = rt.run("打开SA面板", mode="auto")
        self.assertTrue(out["ok"])
        self.assertEqual(out["source"], "rule")

    def test_linked_two_actions_rule(self):
        with tempfile.TemporaryDirectory() as td:
            rt = ActionRuntime(td)
            out = rt.run("打开SA面板并刷新", mode="linked")
        self.assertEqual(out["mode"], "linked")
        self.assertGreaterEqual(len(out["actions"]), 2)

    def test_no_candidate_falls_back_chat(self):
        with tempfile.TemporaryDirectory() as td:
            rt = ActionRuntime(td)
            out = rt.run("解释一下量子力学", mode="auto")
        self.assertFalse(out["ok"])
        self.assertEqual(out["fallback"], "chat")

    def test_command_dry_run(self):
        with tempfile.TemporaryDirectory() as td:
            rt = ActionRuntime(td)
            out = rt.run("执行命令: python --version", mode="auto")
        self.assertTrue(out["ok"])
        self.assertFalse(out["results"][0].get("executed"))


if __name__ == "__main__":
    unittest.main()
