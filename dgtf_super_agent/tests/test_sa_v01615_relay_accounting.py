# -*- coding: utf-8 -*-
"""SA V0.16.15 判据：relay 记账/超时/守卫 + 对冲排除 unreadable + native 标记透传。

覆盖：
  A：workbuddy_web 返回 reply_unreadable 后 relay 到下一 chat 后端：
     attempts 两行、relay 行有成本/耗时、ActionStats/FeedbackMemory 两路都记、
     返回 cost 为真正出答案后端的成本，并带 l6_accounting 标记；
  B：relay 候选已在负缓存期时被跳过，不再绕过 L5 重打；
  C：workbuddy_web 不参与对冲（避免早返回占位）；同一链仍可选 local_llm 对冲胜出；
  D：OptionalBackendLayerExecutor 保留 dispatch 的 l6_accounting 标记；
  E：版本 ≥ 0.16.15。
"""
from __future__ import annotations

import json
import tempfile
import time
import unittest
from pathlib import Path

from dgtf_engine.sa import backend_dispatch as bd
from dgtf_engine.sa.feedback_memory import FeedbackMemory


class _B:
    def __init__(self, name, kind=bd.KIND_CHAT, cost=bd.COST_LOCAL,
                 quality=4, answer="ok", delay=0.0, meta=None):
        self.name = name
        self.kind = kind
        self.cost = cost
        self.quality = quality
        self.answer = answer
        self.delay = delay
        self.meta = dict(meta or {})
        self.calls = 0

    def available(self, ctx):
        return True, ""

    def run(self, task, ctx=None, emit=None):
        self.calls += 1
        if self.delay:
            time.sleep(self.delay)
        return bd.BackendResult(True, answer=self.answer, note="stub",
                                meta=dict(self.meta))


def _planned(*chain):
    return {"chain": list(chain), "reasons": [], "unavailable": []}


def _rows(root):
    p = Path(root) / "dgtf_memory" / "sa_feedback" / "action_stats.json"
    if not p.is_file():
        return {}
    return json.loads(p.read_text(encoding="utf-8")).get("rows") or {}


class TestRelayAccounting(unittest.TestCase):
    def setUp(self):
        bd.reset_negative_cache()
        bd.reset_dispatch_cache(ttl_s=0)

    def tearDown(self):
        bd.reset_negative_cache()
        bd.reset_dispatch_cache(ttl_s=0)

    def test_relay_records_attempt_stats_feedback_cost(self):
        with tempfile.TemporaryDirectory() as td:
            unreadable = _B("workbuddy_web", cost=bd.COST_FREE,
                            answer="请打开网页查看",
                            meta={"reply_unreadable": True})
            reader = _B("workbuddy_chat", cost=bd.COST_EXTERNAL,
                        answer="真实答案")
            reg = bd.BackendRegistry()
            reg.register(unreadable)
            reg.register(reader)
            ctx = {"root": td, "task_class": "chat",
                   "run_id": "r-relay", "record_stats": True,
                   "record_feedback": True, "ignore_dispatch_cache": True}
            out = bd.dispatch("你好", ctx, reg,
                              planned=_planned("workbuddy_web",
                                               "workbuddy_chat"))
            self.assertTrue(out["ok"])
            self.assertEqual(out["backend"], "workbuddy_chat")
            self.assertEqual(out["answer"], "真实答案")
            self.assertEqual(out["stop_reason"], "relay")
            self.assertEqual(out["cost"], bd.COST_EXTERNAL,
                             "返回成本应为真正产答案的 relay 后端")
            names = [a["backend"] for a in out["attempts"]]
            self.assertEqual(names, ["workbuddy_web", "workbuddy_chat"])
            relay_row = out["attempts"][1]
            self.assertTrue(relay_row.get("relay"))
            self.assertTrue(relay_row.get("ok"))
            self.assertEqual(relay_row.get("cost"), bd.COST_EXTERNAL)
            acct = (out.get("meta") or {}).get("l6_accounting") or {}
            self.assertEqual(acct, {"stats": True, "feedback": True})

            rows = _rows(td)
            self.assertEqual(rows["backend|workbuddy_web"]["n"], 1)
            self.assertEqual(rows["backend|workbuddy_chat"]["n"], 1)
            self.assertEqual(rows["backend_class|workbuddy_chat|chat"]["n"], 1)
            eps = FeedbackMemory(td).episodes()
            self.assertEqual([e["backend"] for e in eps],
                             ["workbuddy_web", "workbuddy_chat"])
            self.assertTrue(all(e.get("mode") == "dispatch" for e in eps))

    def test_relay_respects_negative_cache(self):
        with tempfile.TemporaryDirectory() as td:
            unreadable = _B("workbuddy_web", cost=bd.COST_FREE,
                            answer="占位",
                            meta={"reply_unreadable": True})
            reader = _B("workbuddy_chat", cost=bd.COST_EXTERNAL,
                        answer="真实答案")
            reg = bd.BackendRegistry()
            reg.register(unreadable)
            reg.register(reader)
            bd._neg_fail(td, "workbuddy_chat", "chat", 20, task="你好")
            out = bd.dispatch(
                "你好",
                {"root": td, "task_class": "chat",
                 "ignore_dispatch_cache": True},
                reg, planned=_planned("workbuddy_web", "workbuddy_chat"))
            self.assertTrue(out["ok"])
            self.assertEqual(reader.calls, 0,
                             "负缓存期 relay 候选不得被绕过重打")
            self.assertEqual([a["backend"] for a in out["attempts"]],
                             ["workbuddy_web"])
            self.assertEqual(out["backend"], "workbuddy_web")


class TestHedgeSkipsUnreadable(unittest.TestCase):
    def setUp(self):
        bd.reset_negative_cache()
        bd.reset_dispatch_cache(ttl_s=0)

    def tearDown(self):
        bd.reset_negative_cache()
        bd.reset_dispatch_cache(ttl_s=0)

    def test_hedge_chooses_readable_partner(self):
        with tempfile.TemporaryDirectory() as td:
            primary = _B("deepseek_web", cost=bd.COST_FREE, quality=1,
                         answer="慢网页", delay=0.30)
            unreadable = _B("workbuddy_web", cost=bd.COST_FREE, quality=0,
                            answer="占位", delay=0.01,
                            meta={"reply_unreadable": True})
            local = _B("local_llm", cost=bd.COST_LOCAL, quality=4,
                       answer="本地真实答案", delay=0.03)
            reg = bd.BackendRegistry()
            for b in (primary, unreadable, local):
                reg.register(b)
            out = bd.dispatch(
                "你好",
                {"root": td, "task_class": "chat", "hedge_after_ms": 10,
                 "ignore_dispatch_cache": True},
                reg,
                planned=_planned("deepseek_web", "workbuddy_web",
                                 "local_llm"))
            self.assertTrue(out["ok"])
            self.assertEqual(out["backend"], "local_llm")
            self.assertEqual(out["answer"], "本地真实答案")
            self.assertFalse((out.get("meta") or {}).get("relayed_from"))
            self.assertEqual(unreadable.calls, 0,
                             "unreadable 后端不应被选作对冲伙伴")
            time.sleep(0.35)


class TestOptionalBackendAccounting(unittest.TestCase):
    def test_optional_executor_keeps_l6_marker(self):
        from dgtf_engine.sa.native.optional_backend import (
            OptionalBackendLayerExecutor)
        with tempfile.TemporaryDirectory() as td:
            reg = bd.BackendRegistry()
            reg.register(_B("local_llm", answer="可选答案"))
            ex = OptionalBackendLayerExecutor(
                None, reg, {"root": td, "task_class": "chat",
                            "ignore_dispatch_cache": True})
            ans, name = ex._answer("你好")
            self.assertEqual(ans, "可选答案")
            self.assertEqual(name, "local_llm")
            self.assertEqual(ex.accounting,
                             {"stats": True, "feedback": True})
            self.assertEqual(
                ((ex._backend_meta or {}).get("l6_accounting") or {}),
                {"stats": True, "feedback": True})


class TestVersion(unittest.TestCase):
    def test_semver_ge(self):
        from dgtf_engine.sa.version import SEMVER, VERSION
        self.assertGreaterEqual(
            tuple(int(x) for x in SEMVER.split(".")), (0, 16, 15))
        self.assertRegex(VERSION, r"^V\d+\.\d+\.\d+$")


if __name__ == "__main__":
    unittest.main()
