# -*- coding: utf-8 -*-
"""SA V0.16.8 判据：dispatch 尝试回流 FeedbackMemory（episode + backend Q）。

覆盖：
  A：成功/失败尝试各写一条 episode（backend/ok/reward/task_class 正确），
     backend_q 表有 backend:<name> 记录且 visits 递增；
  B：开关 record_feedback=False 不写；缺省跟随 record_stats（ctx 无 root 不写）；
  C：负缓存跳过行不写 episode；
  D：闭环：两次成功 dispatch 后 FeedbackMemory.prefer_backend 选回该后端；
  E：对冲败方（hedged_out）不写 episode，胜出方写；
  F：版本 ≥ 0.16.8。
"""
from __future__ import annotations

import tempfile
import time
import unittest

from dgtf_engine.sa import backend_dispatch as bd
from dgtf_engine.sa.feedback_memory import FeedbackMemory, _task_class


class _B:
    def __init__(self, name, kind=bd.KIND_CHAT, cost=bd.COST_LOCAL,
                 quality=4, ok=True, note="stub", delay=0.0):
        self.name = name
        self.kind = kind
        self.cost = cost
        self.quality = quality
        self.ok = ok
        self.note = note
        self.delay = delay
        self.calls = 0

    def available(self, ctx):
        return True, ""

    def run(self, task, ctx=None, emit=None):
        self.calls += 1
        if self.delay:
            time.sleep(self.delay)
        return bd.BackendResult(self.ok, answer="ok" if self.ok else "",
                                note=self.note)


def _planned(*chain):
    return {"chain": list(chain), "reasons": [], "unavailable": []}


class TestDispatchFeedbackMemory(unittest.TestCase):
    def setUp(self):
        bd.reset_negative_cache()

    def tearDown(self):
        bd.reset_negative_cache()

    def test_success_and_failure_episodes(self):
        with tempfile.TemporaryDirectory() as td:
            reg = bd.BackendRegistry()
            reg.register(_B("local_llm", ok=True))
            reg.register(_B("workbuddy_chat", ok=False, note="boom"))
            out = bd.dispatch("你好", {"root": td}, reg,
                              planned=_planned("local_llm"))
            self.assertTrue(out["ok"])
            fm = FeedbackMemory(td)
            eps = fm.episodes()
            self.assertEqual(len(eps), 1)
            ep = eps[0]
            self.assertEqual(ep["backend"], "local_llm")
            self.assertTrue(ep["ok"])
            self.assertEqual(ep["reward"], 1.0)
            self.assertEqual(ep["mode"], "dispatch")
            # V0.16.13 起 dispatch 在 ctx 无 capability_class 时按 task_cls
            # 映射默认 capability（chat→answer），与 arch/sa_core 同口径。
            self.assertEqual(ep["task_class"], _task_class("你好", "answer"))
            q = fm.backend_q_table().get("q") or {}
            st = q.get(_task_class("你好", "answer") + "|answer")
            self.assertIn("backend:local_llm", st or {})
            self.assertEqual(st["backend:local_llm"]["visits"], 1)

            out2 = bd.dispatch("你好", {"root": td}, reg,
                               planned=_planned("workbuddy_chat"))
            self.assertFalse(out2["ok"])
            eps2 = fm.episodes()
            self.assertEqual(len(eps2), 2)
            self.assertEqual(eps2[-1]["backend"], "workbuddy_chat")
            self.assertFalse(eps2[-1]["ok"])
            self.assertEqual(eps2[-1]["reward"], 0.0)

    def test_switch_follows_record_stats(self):
        with tempfile.TemporaryDirectory() as td:
            reg = bd.BackendRegistry()
            reg.register(_B("local_llm"))
            # 无 root 缺省不写（也不落工作区）
            bd.dispatch("你好", {}, reg, planned=_planned("local_llm"))
            # record_feedback=False 显式关
            bd.dispatch("你好", {"root": td, "record_feedback": False}, reg,
                        planned=_planned("local_llm"))
            self.assertEqual(len(FeedbackMemory(td).episodes()), 0)
            # record_feedback=True 显式开
            bd.dispatch("你好", {"root": td, "record_feedback": True}, reg,
                        planned=_planned("local_llm"))
            self.assertEqual(len(FeedbackMemory(td).episodes()), 1)

    def test_negative_cache_skip_no_episode(self):
        with tempfile.TemporaryDirectory() as td:
            reg = bd.BackendRegistry()
            reg.register(_B("local_llm", ok=False, note="boom"))
            ctx = {"root": td}
            bd.dispatch("你好", ctx, reg, planned=_planned("local_llm"))
            r2 = bd.dispatch("你好", ctx, reg, planned=_planned("local_llm"))
            self.assertEqual(r2["attempts"][0]["note"],
                             "negative_cache_open")
            self.assertEqual(len(FeedbackMemory(td).episodes()), 1)

    def test_closed_loop_prefer_backend(self):
        with tempfile.TemporaryDirectory() as td:
            reg = bd.BackendRegistry()
            reg.register(_B("local_llm", ok=True))
            for _ in range(2):
                bd.dispatch("你好", {"root": td}, reg,
                            planned=_planned("local_llm"))
            pref = FeedbackMemory(td).prefer_backend("你好", "")
            self.assertEqual(pref.get("backend"), "local_llm")
            self.assertGreaterEqual(int(pref.get("n") or 0), 2)

    def test_hedge_loser_not_recorded(self):
        with tempfile.TemporaryDirectory() as td:
            reg = bd.BackendRegistry()
            reg.register(_B("local_llm", delay=0.20))
            reg.register(_B("workbuddy_chat"))
            r = bd.dispatch("你好",
                            {"root": td, "hedge_after_ms": 20,
                             "ignore_dispatch_cache": True},
                            reg,
                            planned=_planned("local_llm", "workbuddy_chat"))
            self.assertTrue(r["ok"])
            self.assertEqual(r["backend"], "workbuddy_chat")
            eps = FeedbackMemory(td).episodes()
            self.assertEqual([e["backend"] for e in eps], ["workbuddy_chat"])


class TestVersion(unittest.TestCase):
    def test_semver_ge(self):
        from dgtf_engine.sa.version import SEMVER, VERSION
        self.assertGreaterEqual(
            tuple(int(x) for x in SEMVER.split(".")), (0, 16, 8))
        self.assertRegex(VERSION, r"^V\d+\.\d+\.\d+$")


if __name__ == "__main__":
    unittest.main()
