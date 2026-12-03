# -*- coding: utf-8 -*-
"""SA 纯对话人味层 + 纯对话排除 mission 的回归测试。"""
from __future__ import annotations

import unittest

from dgtf_super_agent.src import backend_dispatch as bd
from dgtf_super_agent.src.dgtf_arch import chat_style as cs

_FENCE = chr(96) * 3


class TestChatStyle(unittest.TestCase):
    def test_tone_detection(self):
        self.assertEqual(cs.detect_tone("今天好累啊"), "emotional")
        self.assertEqual(cs.detect_tone("解释一下快速排序的递归原理"), "technical")
        self.assertEqual(cs.detect_tone("你好呀"), "casual")

    def test_smalltalk(self):
        self.assertTrue(cs.is_smalltalk("你好"))
        self.assertTrue(cs.is_smalltalk("谢谢"))
        self.assertFalse(cs.is_smalltalk("解释一下快速排序"))

    def test_prompt_is_human_and_no_meta(self):
        p = cs.build_system_prompt("casual", extra="叫我小周")
        self.assertIn("朋友型", p)
        self.assertIn("叫我小周", p)
        self.assertNotIn("该任务被判定为纯回答", p)
        self.assertNotIn("Super Agent", p)

    def test_humanize_removes_robot_boilerplate(self):
        raw = ("作为一个AI，我来回答。\n\n今天先歇会儿吧。\n\n"
               "希望以上回答对你有帮助")
        out = cs.humanize(raw, "casual")
        self.assertNotIn("作为一个AI", out)
        self.assertNotIn("希望以上回答", out)
        self.assertIn("今天先歇会儿吧", out)

    def test_humanize_keeps_code_fence(self):
        raw = "看这段：\n" + _FENCE + "python\nprint(1)\n" + _FENCE
        out = cs.humanize(raw, "technical")
        self.assertIn("print(1)", out)
        self.assertEqual(out.count(_FENCE), 2)

    def test_temperature_order(self):
        self.assertGreater(cs.TEMPERATURE["casual"], cs.TEMPERATURE["technical"])


class _Fake(bd.BackendPort):
    kind = bd.KIND_HYBRID
    cost = bd.COST_LOCAL
    quality = 2
    capabilities = ("local", "deterministic")

    def __init__(self, name, kind=None, quality=2, cost=bd.COST_LOCAL):
        self.name = name
        self.kind = kind or bd.KIND_HYBRID
        self.quality = quality
        self.cost = cost

    def available(self, ctx):
        return True, ""

    def run(self, task, ctx=None, emit=None):
        return bd.BackendResult(True, answer="x", note="fake")


class TestChatDispatch(unittest.TestCase):
    def _plan(self, task):
        reg = bd.BackendRegistry()
        reg.register(_Fake("mission"))
        reg.register(_Fake("remote", kind=bd.KIND_CHAT, quality=5,
                           cost=bd.COST_PAID))
        return bd.plan(task, {"budget_mode": "local_first"}, reg)

    def test_greeting_excludes_mission(self):
        p = self._plan("你好")
        self.assertNotIn("mission", p["chain"])
        self.assertIn("remote", p["chain"])

    def test_status_task_keeps_mission(self):
        p = self._plan("系统巡检状态")
        self.assertIn("mission", p["chain"])


if __name__ == "__main__":
    unittest.main()


class TestTaskAnswerHumanize(unittest.TestCase):
    def test_strips_task_prefix_and_robot(self):
        raw = "任务完成：作为一个AI，我已写好文件。\n\n希望以上回答对你有帮助"
        out = cs.humanize_task_answer(raw)
        self.assertTrue(out.startswith("我已写好文件"))
        self.assertNotIn("作为一个AI", out)
        self.assertNotIn("希望以上回答", out)

    def test_keeps_code_fence(self):
        raw = "执行结果：\n" + _FENCE + "python\nprint(1)\n" + _FENCE
        out = cs.humanize_task_answer(raw)
        self.assertIn("print(1)", out)
        self.assertEqual(out.count(_FENCE), 2)

    def test_empty_safe(self):
        self.assertEqual(cs.humanize_task_answer(""), "")


class TestReplyStyle(unittest.TestCase):
    def test_concise_style(self):
        p = cs.build_system_prompt("casual", reply_style="concise")
        self.assertIn("更简洁", p)

    def test_professional_style(self):
        p = cs.build_system_prompt("technical", reply_style="professional")
        self.assertIn("专业克制", p)

    def test_natural_style_no_extra_rule(self):
        p = cs.build_system_prompt("casual", reply_style="natural")
        self.assertNotIn("更简洁", p)
        self.assertNotIn("专业克制", p)

