# -*- coding: utf-8 -*-
"""SA V0.16.4 判据：dispatch 负缓存（短时跳过刚失败的后端）。

覆盖：
  A：首次失败记入负缓存；第二次同 (root,name,class) 直接跳过不调用；
     成功后端清缓存、ignore_negative_cache 可重试；
  B：TTL 过期后恢复尝试；actions/planned_actions/dry 不记负缓存；
  C：版本 0.16.4。
"""
from __future__ import annotations

import tempfile
import unittest
from unittest import mock

from dgtf_engine.sa import backend_dispatch as bd


class _Flaky:
    def __init__(self, name, ok=False):
        self.name = name
        self.kind = bd.KIND_CHAT
        self.cost = bd.COST_LOCAL
        self.quality = 4
        self.ok = ok
        self.calls = 0

    def available(self, ctx):
        return True, ""

    def run(self, task, ctx=None, emit=None):
        self.calls += 1
        if self.ok:
            return bd.BackendResult(True, answer="ok", note="stub")
        raise RuntimeError("boom")


class TestNegativeCache(unittest.TestCase):
    def setUp(self):
        bd.reset_negative_cache()

    def tearDown(self):
        bd.reset_negative_cache()

    def test_failed_backend_skipped_then_retried_after_ttl(self):
        with tempfile.TemporaryDirectory() as td:
            a = _Flaky("a", ok=False)
            b = _Flaky("b", ok=True)
            reg = bd.BackendRegistry()
            reg.register(a)
            reg.register(b)
            ctx = {"root": td}
            out1 = bd.dispatch("你好", ctx, reg)
            self.assertTrue(out1["ok"])
            self.assertEqual((a.calls, b.calls), (1, 1))
            self.assertEqual(out1["attempts"][0]["backend"], "a")

            out2 = bd.dispatch("你好", ctx, reg)
            self.assertTrue(out2["ok"])
            self.assertEqual(a.calls, 1, "负缓存期内不应再调失败后端")
            self.assertEqual(b.calls, 2)
            self.assertEqual(out2["attempts"][0]["note"],
                             "negative_cache_open")

            out3 = bd.dispatch("你好", dict(ctx, ignore_negative_cache=True),
                               reg)
            self.assertTrue(out3["ok"])
            self.assertEqual(a.calls, 2, "ignore_negative_cache 应重试")

            # ★ V0.16.7 起 dispatch 尝试回流 ActionStats：a 已有 2 次失败、b 3 次成功，
            #   plan 健康位会把 b 排前，a 不再被自然重试；这里钉住链序以单独验证负缓存 TTL。
            planned = {"chain": ["a", "b"], "reasons": [], "unavailable": []}
            with mock.patch("time.time", return_value=9e12):
                out4 = bd.dispatch("你好", ctx, reg, planned=planned)
            self.assertTrue(out4["ok"])
            self.assertEqual(a.calls, 3, "TTL 过期后应恢复尝试")

    def test_success_clears_and_action_backends_not_cached(self):
        with tempfile.TemporaryDirectory() as td:
            bd._neg_fail(td, "actions", "write", 20, task="t")
            self.assertFalse(bd.negative_blocked(td, "actions", "write", task="t"))
            bd._neg_fail(td, "planned_actions", "write", 20, task="t")
            self.assertFalse(bd.negative_blocked(td, "planned_actions", "write", task="t"))
            bd._neg_fail(td, "dry", "chat", 20, task="t")
            self.assertFalse(bd.negative_blocked(td, "dry", "chat", task="t"))
            bd._neg_fail(td, "web", "chat", 20, task="t")
            self.assertTrue(bd.negative_blocked(td, "web", "chat", task="t"))
            self.assertFalse(bd.negative_blocked(td, "web", "chat", task="other"))
            bd._neg_ok(td, "web", "chat", task="t")
            self.assertFalse(bd.negative_blocked(td, "web", "chat", task="t"))


class TestVersion(unittest.TestCase):
    def test_semver(self):
        from dgtf_engine.sa.version import SEMVER, VERSION
        self.assertGreaterEqual(tuple(int(x) for x in SEMVER.split(".")), (0, 16, 4))
        self.assertRegex(VERSION, r"^V\d+\.\d+\.\d+$")


if __name__ == "__main__":
    unittest.main()
