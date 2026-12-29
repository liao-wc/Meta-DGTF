# -*- coding: utf-8 -*-
"""SA V0.16.7 判据：dispatch 尝试回流 ActionStats（L6 审计回流闭环）。

覆盖：
  A：成功尝试写 backend|name 与 backend_class|name|class 两行，backend_stats 可见；
  B：开关：无 root 默认不写、record_stats=False 不写、record_stats=True 强制写；
  C：失败尝试累计到 n≥4 后，failing_backends 据此开熔断，下一次 dispatch 被 circuit_open 跳过（且跳过行不写统计）；
  D：负缓存跳过行（negative_cache_open）不写统计；
  E：对冲失败方（hedged_out）不写统计，胜出方写；
  F：版本 ≥ 0.16.7。
"""
from __future__ import annotations

import json
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from dgtf_engine.sa import backend_dispatch as bd
from dgtf_engine.sa import backend_router as br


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


def _read_stats(root):
    p = (Path(root) / "dgtf_memory" / "sa_feedback"
         / "action_stats.json")
    if not p.is_file():
        return {}
    return json.loads(p.read_text(encoding="utf-8")).get("rows") or {}


class TestDispatchStatsFeedback(unittest.TestCase):
    def test_success_recorded_both_rows(self):
        with tempfile.TemporaryDirectory() as td:
            reg = bd.BackendRegistry()
            reg.register(_B("local_llm"))
            out = bd.dispatch("你好", {"root": td}, reg,
                              planned=_planned("local_llm"))
            self.assertTrue(out["ok"])
            rows = _read_stats(td)
            self.assertEqual(rows["backend|local_llm"]["n"], 1)
            self.assertEqual(rows["backend|local_llm"]["ok"], 1)
            self.assertEqual(rows["backend_class|local_llm|chat"]["n"], 1)
            self.assertEqual(rows["backend_class|local_llm|chat"]["ok"], 1)
            self.assertEqual(br.backend_stats(td)["local_llm"]["n"], 1)

    def test_switch_semantics(self):
        with tempfile.TemporaryDirectory() as td:
            reg = bd.BackendRegistry()
            reg.register(_B("local_llm"))
            with mock.patch.object(bd, "_record_backend_stat") as spy:
                bd.dispatch("你好", {}, reg, planned=_planned("local_llm"))
                self.assertEqual(spy.call_count, 0)
                bd.dispatch("你好", {"root": td, "record_stats": False}, reg,
                            planned=_planned("local_llm"))
                self.assertEqual(spy.call_count, 0)
                bd.dispatch("你好", {"record_stats": True}, reg,
                            planned=_planned("local_llm"))
                self.assertEqual(spy.call_count, 1)

    def test_failures_feed_circuit_breaker(self):
        with tempfile.TemporaryDirectory() as td:
            stub = _B("local_llm", ok=False, note="boom")
            reg = bd.BackendRegistry()
            reg.register(stub)
            ctx = {"root": td, "ignore_negative_cache": True,
                   "ignore_circuit": True}
            for i in range(4):
                r = bd.dispatch("你好", ctx, reg,
                                planned=_planned("local_llm"))
                self.assertFalse(r["ok"])
            rows = _read_stats(td)
            self.assertEqual(rows["backend|local_llm"]["n"], 4)
            self.assertEqual(rows["backend|local_llm"]["ok"], 0)

            from dgtf_engine.sa.arch.action_runtime import failing_backends
            excl = failing_backends(td, min_n=4, max_success=0.35,
                                    task_cls="chat")
            self.assertIn("local_llm", excl)
            self.assertIn("local_llm", br.circuit_blocked_names(td, "chat"))

            calls_before = stub.calls
            r2 = bd.dispatch("你好", {"root": td, "ignore_negative_cache": True},
                             reg, planned=_planned("local_llm"))
            self.assertFalse(r2["ok"])
            self.assertEqual(r2["attempts"][0]["note"], "circuit_open")
            self.assertEqual(stub.calls, calls_before)
            # 跳过行不写统计
            self.assertEqual(_read_stats(td)["backend|local_llm"]["n"], 4)

    def test_negative_cache_skip_not_recorded(self):
        with tempfile.TemporaryDirectory() as td:
            reg = bd.BackendRegistry()
            reg.register(_B("local_llm", ok=False, note="boom"))
            ctx = {"root": td}
            r1 = bd.dispatch("你好", ctx, reg, planned=_planned("local_llm"))
            self.assertFalse(r1["ok"])
            r2 = bd.dispatch("你好", ctx, reg, planned=_planned("local_llm"))
            self.assertEqual(r2["attempts"][0]["note"], "negative_cache_open")
            rows = _read_stats(td)
            self.assertEqual(rows["backend|local_llm"]["n"], 1)

    def test_hedge_loser_not_recorded(self):
        with tempfile.TemporaryDirectory() as td:
            slow = _B("local_llm", delay=0.20)
            fast = _B("workbuddy_chat")
            reg = bd.BackendRegistry()
            reg.register(slow)
            reg.register(fast)
            r = bd.dispatch("你好",
                            {"root": td, "hedge_after_ms": 20,
                             "ignore_dispatch_cache": True},
                            reg,
                            planned=_planned("local_llm", "workbuddy_chat"))
            self.assertTrue(r["ok"])
            self.assertEqual(r["backend"], "workbuddy_chat")
            rows = _read_stats(td)
            self.assertEqual(rows["backend|workbuddy_chat"]["n"], 1)
            self.assertEqual(rows["backend|workbuddy_chat"]["ok"], 1)
            self.assertNotIn("backend|local_llm", rows)


class TestVersion(unittest.TestCase):
    def test_semver_ge(self):
        from dgtf_engine.sa.version import SEMVER, VERSION
        self.assertGreaterEqual(
            tuple(int(x) for x in SEMVER.split(".")), (0, 16, 7))
        self.assertRegex(VERSION, r"^V\d+\.\d+\.\d+$")


if __name__ == "__main__":
    unittest.main()
