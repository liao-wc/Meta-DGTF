# -*- coding: utf-8 -*-
"""判据：答案不可读时 dispatch 自动接力下一个 chat 后端。"""
from __future__ import annotations

import unittest

from dgtf_super_agent.src import backend_dispatch as bd


class UnreadableBackend(bd.BackendPort):
    name = "unreadable"
    kind = bd.KIND_CHAT
    capabilities = ("chat",)
    cost = bd.COST_FREE

    def available(self, ctx):
        return True, ""

    def run(self, task, ctx=None, emit=None):
        return bd.BackendResult(True, answer="已提交，正文不可读", progress=True,
                                meta={"reply_unreadable": True})


class RealAnswerBackend(bd.BackendPort):
    name = "real_answer"
    kind = bd.KIND_CHAT
    capabilities = ("chat",)
    cost = bd.COST_LOCAL  # 排在 unreadable 后面，才会被当兜底接力

    def available(self, ctx):
        return True, ""

    def run(self, task, ctx=None, emit=None):
        return bd.BackendResult(True, answer="REAL_ANSWER", progress=True)


class TestDispatchRelay(unittest.TestCase):
    def test_relay_when_answer_unreadable(self):
        reg = bd.BackendRegistry()
        reg.register(UnreadableBackend())
        reg.register(RealAnswerBackend())
        events = []
        out = bd.dispatch("测试", {}, reg, emit=events.append)
        self.assertTrue(out["ok"])
        self.assertEqual(out["answer"], "REAL_ANSWER")
        self.assertEqual(out["backend"], "real_answer")
        self.assertEqual(out["stop_reason"], "relay")
        self.assertIn("relayed_from", out["meta"])
        types = [e.get("type") for e in events]
        self.assertIn("dispatch_relay", types)
        self.assertIn("dispatch_relay_done", types)

    def test_no_relay_when_disabled(self):
        reg = bd.BackendRegistry()
        reg.register(UnreadableBackend())
        reg.register(RealAnswerBackend())
        out = bd.dispatch("测试", {"allow_relay": False}, reg)
        self.assertEqual(out["backend"], "unreadable")
        self.assertIn("不可读", out["answer"])

    def test_no_relay_when_answer_readable(self):
        reg = bd.BackendRegistry()
        reg.register(RealAnswerBackend())
        out = bd.dispatch("测试", {}, reg)
        self.assertEqual(out["stop_reason"], "ok")


if __name__ == "__main__":
    unittest.main()
