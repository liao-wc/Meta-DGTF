# -*- coding: utf-8 -*-
"""LLM App 控制工具测试（fake LLM，不触网）。"""
from __future__ import annotations

import unittest
from types import SimpleNamespace

from dgtf_engine.sa.arch.app_tools import (
    looks_like_app_control, plan_with_llm, validate_tool_call)


class _FakeLLM:
    def __init__(self, calls):
        self.calls = calls

    def chat(self, messages, **kwargs):
        return SimpleNamespace(content="", tool_calls=self.calls)


def _call(name, args):
    return SimpleNamespace(function=SimpleNamespace(
        name=name, arguments=__import__("json").dumps(args)))


class TestAppTools(unittest.TestCase):
    def test_validate_open_sheet(self):
        self.assertTrue(validate_tool_call("open_sheet",
                                           {"target": "view-agent"})["ok"])
        self.assertFalse(validate_tool_call("open_sheet",
                                            {"target": "bad"})["ok"])

    def test_plan_executes_tool_calls(self):
        out = plan_with_llm("把工作区切到SA面板那边",
                            _FakeLLM([_call("open_sheet",
                                            {"target": "view-agent"})]))
        self.assertTrue(out.get("ok"))
        self.assertEqual(out["actions"][0]["target"], "view-agent")

    def test_plan_rejects_bad_command(self):
        out = plan_with_llm("执行命令: rm -rf /",
                            _FakeLLM([_call("run_command",
                                            {"command": "rm -rf /"})]))
        self.assertFalse(out.get("ok"))

    def test_looks_like_hint(self):
        self.assertTrue(looks_like_app_control("帮我把界面切到SA面板"))
        self.assertFalse(looks_like_app_control("解释一下量子力学"))
