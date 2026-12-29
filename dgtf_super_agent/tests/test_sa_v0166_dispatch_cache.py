# -*- coding: utf-8 -*-
"""SA V0.16.6 判据：L5 dispatch 级答案缓存（显式开启，纯 chat）。

覆盖：
  A：纯 chat 成功结果命中缓存（不重复调用后端，stop_reason=cache_hit，
     attempts 记 dispatch_cache_hit，发 dispatch_cache_hit 事件）；
  B：默认关闭 / ignore_dispatch_cache / 上下文指纹变化会 miss；
  C：web_fresh / code_read / 带 history 不缓存；TTL 过期后重新调用；
  D：版本 0.16.6。
"""
from __future__ import annotations

import unittest
from unittest import mock

from dgtf_engine.sa import backend_dispatch as bd


class _S:
    def __init__(self, name, answer="ok"):
        self.name = name
        self.kind = bd.KIND_CHAT
        self.cost = bd.COST_LOCAL
        self.quality = 4
        self.answer = answer
        self.calls = 0

    def available(self, ctx):
        return True, ""

    def run(self, task, ctx=None, emit=None):
        self.calls += 1
        return bd.BackendResult(True, answer=self.answer, note="stub")


class TestDispatchCache(unittest.TestCase):
    def setUp(self):
        bd.reset_dispatch_cache(ttl_s=60)

    def tearDown(self):
        bd.reset_dispatch_cache(0)

    def _reg(self, *bs):
        r = bd.BackendRegistry()
        for b in bs:
            r.register(b)
        return r

    def test_hit_and_miss_controls(self):
        s = _S("local_llm", "cached")
        reg = self._reg(s)
        ctx = {"dispatch_cache": True}
        ev = []
        out1 = bd.dispatch("你好", ctx, reg)
        self.assertTrue(out1["ok"])
        self.assertEqual(s.calls, 1)
        out2 = bd.dispatch("你好", ctx, reg, emit=ev.append)
        self.assertTrue(out2["ok"])
        self.assertEqual(s.calls, 1, "缓存命中不应再调后端")
        self.assertEqual(out2["stop_reason"], "cache_hit")
        self.assertTrue((out2["meta"] or {}).get("cached"))
        self.assertEqual(out2["attempts"][0]["note"], "dispatch_cache_hit")
        self.assertTrue(any(e.get("type") == "dispatch_cache_hit" for e in ev))

        out3 = bd.dispatch("你好", ctx, reg, planned={"chain": ["local_llm"],
                                                     "reasons": [], "unavailable": []})
        self.assertTrue(out3["ok"])
        self.assertEqual(s.calls, 1)
        # 默认关闭
        out4 = bd.dispatch("你好", {}, reg)
        self.assertTrue(out4["ok"])
        self.assertEqual(s.calls, 2)
        # ignore 关闭缓存
        out5 = bd.dispatch("你好", dict(ctx, ignore_dispatch_cache=True), reg)
        self.assertTrue(out5["ok"])
        self.assertEqual(s.calls, 3)
        # 上下文指纹变化 ⇒ miss
        out6 = bd.dispatch("你好", dict(ctx, system_extra="x"), reg)
        self.assertTrue(out6["ok"])
        self.assertEqual(s.calls, 4)
        self.assertTrue(bd.dispatch_cache_stats()["stats"]["hit"] >= 1)

    def test_non_chat_and_history_not_cached(self):
        w = _S("deepseek_web", "weather")
        reg = self._reg(w)
        ctx = {"dispatch_cache": True}
        bd.dispatch("今天北京天气怎么样", ctx, reg)
        bd.dispatch("今天北京天气怎么样", ctx, reg)
        self.assertEqual(w.calls, 2, "web_fresh 不应缓存")

        r2 = self._reg(_S("local_llm", "a"))
        bd.dispatch("你好", dict(ctx, history=[{"role": "user", "content": "hi"}]),
                    r2)
        bd.dispatch("你好", dict(ctx, history=[{"role": "user", "content": "hi"}]),
                    r2)
        self.assertEqual(r2.get("local_llm").calls, 2, "带 history 不应缓存")

    def test_ttl_expiry(self):
        bd.reset_dispatch_cache(ttl_s=0.05)
        s = _S("local_llm", "ttl")
        reg = self._reg(s)
        ctx = {"dispatch_cache": True}
        with mock.patch("time.time", return_value=1000.0):
            bd.dispatch("你好", ctx, reg)
            bd.dispatch("你好", ctx, reg)
        self.assertEqual(s.calls, 1)
        with mock.patch("time.time", return_value=1100.0):
            bd.dispatch("你好", ctx, reg)
        self.assertEqual(s.calls, 2, "TTL 过期后应重新调用")


class TestVersion(unittest.TestCase):
    def test_semver(self):
        from dgtf_engine.sa.version import SEMVER, VERSION
        self.assertGreaterEqual(tuple(int(x) for x in SEMVER.split(".")),
                                (0, 16, 6))
        self.assertRegex(VERSION, r"^V\d+\.\d+\.\d+$")


if __name__ == "__main__":
    unittest.main()
