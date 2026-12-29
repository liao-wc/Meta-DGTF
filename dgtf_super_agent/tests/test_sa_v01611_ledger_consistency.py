# -*- coding: utf-8 -*-
"""SA V0.16.11 判据：L6 账本并发安全 + arch 去重 + 熔断跨类保留。

覆盖：
  A：并发 ActionStats.record → n 不丢；并发 FeedbackMemory 更新 backend Q →
     visits 不丢；并发 add_episode → 条数不丢；
  B：dispatch 已接管统计/反馈时，trace_arch 不再重复记 backend 行、
     FeedbackMemory.record_arch 不再二次更新 backend Q（运行级 episode 保留）；
  C：一次失败降级后 arch 状态为 pass，也不会把失败尝试改写成成功；
  D：dispatch 未接管时 trace_arch 仍按原契约记 backend 行（兼容）；
  E：failing_backends 按完整 class|name key 保留，不因另一 task_cls 失败
     抹掉既有类别的冷却记录；
  F：版本 ≥ 0.16.11。
"""
from __future__ import annotations

import json
import tempfile
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from dgtf_engine.sa import backend_dispatch as bd
from dgtf_engine.sa.arch.action_runtime import ActionStats, trace_arch
from dgtf_engine.sa.feedback_memory import FeedbackMemory


class _B:
    def __init__(self, name, ok=True, answer="ok", delay=0.0):
        self.name = name
        self.kind = bd.KIND_CHAT
        self.cost = bd.COST_LOCAL
        self.quality = 4
        self.ok = ok
        self.answer = answer
        self.delay = delay
        self.calls = 0

    def available(self, ctx):
        return True, ""

    def run(self, task, ctx=None, emit=None):
        self.calls += 1
        if self.delay:
            time.sleep(self.delay)
        return bd.BackendResult(self.ok, answer=self.answer if self.ok else "",
                                note="stub" if self.ok else "boom")


def _rows(root):
    p = Path(root) / "dgtf_memory" / "sa_feedback" / "action_stats.json"
    if not p.is_file():
        return {}
    return json.loads(p.read_text(encoding="utf-8")).get("rows") or {}


def _arch(out, run_id="rt-dedupe"):
    """按 pipeline.trace_arch 的入参形状，把 dispatch 结果包成 arch。"""
    return {
        "run_id": run_id, "task": "你好", "status": "pass", "ms": 25,
        "answer": str(out.get("answer") or ""),
        "decision": {"need": "answer", "capability_class": "answer"},
        "engine": {"name": "dgtf_native", "backend": out.get("backend"),
                   "meta": dict(out.get("meta") or {}),
                   "attempts": list(out.get("attempts") or [])},
    }


class TestLedgerConcurrency(unittest.TestCase):
    def test_concurrent_action_stats_no_loss(self):
        with tempfile.TemporaryDirectory() as td:
            st = ActionStats(td)
            n_threads, n_each = 8, 20

            def _work(_i):
                # 每次新建实例，模拟 dispatch/arch 各自临时构造
                for _ in range(n_each):
                    ActionStats(td).record("backend", "x", False, 10.0)

            with ThreadPoolExecutor(max_workers=n_threads) as ex:
                list(ex.map(_work, range(n_threads)))
            row = _rows(td).get("backend|x") or {}
            self.assertEqual(row.get("n"), n_threads * n_each)
            self.assertEqual(row.get("ok"), 0)

    def test_concurrent_feedback_q_and_episodes_no_loss(self):
        with tempfile.TemporaryDirectory() as td:
            n_threads, n_each = 6, 15

            def _work(tid):
                # 每次新建实例，验证路径锁而不是实例锁
                for i in range(n_each):
                    fm = FeedbackMemory(td)
                    fm.update_backend_q("answer", "answer", "local_llm", 1.0)
                    fm.add_episode({"task": "t", "task_class": "answer",
                                    "mode": "dispatch", "backend": "local_llm",
                                    "ok": True, "reward": 1.0,
                                    "run_id": "r-%d-%d" % (tid, i)})

            with ThreadPoolExecutor(max_workers=n_threads) as ex:
                list(ex.map(_work, range(n_threads)))
            fm = FeedbackMemory(td)
            eps = fm.episodes()
            self.assertEqual(len(eps), n_threads * n_each)
            self.assertEqual(len({e.get("run_id") for e in eps}),
                             n_threads * n_each)
            hit = ((fm.backend_q_table().get("q") or {})
                   .get("answer|answer", {}).get("backend:local_llm") or {})
            self.assertEqual(hit.get("visits"), n_threads * n_each)


class TestArchDedupe(unittest.TestCase):
    def test_dispatch_accounting_not_doubled_by_arch(self):
        with tempfile.TemporaryDirectory() as td:
            reg = bd.BackendRegistry()
            reg.register(_B("local_llm"))
            ctx = {"root": td, "task_class": "chat",
                   "capability_class": "answer", "run_id": "r-dedupe",
                   "record_stats": True, "record_feedback": True,
                   "ignore_dispatch_cache": True}
            out = bd.dispatch("你好", ctx, reg)
            self.assertTrue(out["ok"])
            acct = (out.get("meta") or {}).get("l6_accounting") or {}
            self.assertEqual(acct, {"stats": True, "feedback": True})

            arch = _arch(out)
            self.assertTrue(trace_arch(td, arch).startswith("arch-"))
            fm = FeedbackMemory(td)
            fm.record_arch(arch, ctx=ctx)

            rows = _rows(td)
            self.assertEqual(rows["backend|local_llm"]["n"], 1,
                             "dispatch 已记一次，trace_arch 不应再记一次")
            self.assertEqual(rows["backend|local_llm"]["ok"], 1)
            self.assertEqual(rows["arch|local_llm"]["n"], 1,
                             "运行级 arch 汇总仍应保留")

            eps = fm.episodes()
            self.assertEqual(len(eps), 2)
            arch_ep = [e for e in eps if e.get("mode") != "dispatch"][0]
            self.assertEqual(arch_ep.get("backend_accounted_by"), "dispatch")
            hit = ((fm.backend_q_table().get("q") or {})
                   .get("answer|answer", {}).get("backend:local_llm") or {})
            self.assertEqual(hit.get("visits"), 1,
                             "backend Q 只由 dispatch 更新一次")
            scores = fm.backend_scores("answer")
            self.assertEqual(len(scores), 1)
            self.assertEqual(scores[0]["backend"], "local_llm")
            self.assertEqual(scores[0]["n"], 1,
                             "运行级 episode 不重复计入 backend_scores")

    def test_failed_attempt_not_rewritten_as_success(self):
        with tempfile.TemporaryDirectory() as td:
            reg = bd.BackendRegistry()
            reg.register(_B("local_llm", ok=False))
            reg.register(_B("workbuddy_chat", ok=True, answer="fallback"))
            ctx = {"root": td, "task_class": "chat",
                   "capability_class": "answer", "run_id": "r-fallback",
                   "record_stats": True, "record_feedback": True,
                   "ignore_dispatch_cache": True,
                   "ignore_negative_cache": True}
            out = bd.dispatch("你好", ctx, reg,
                              planned={"chain": ["local_llm", "workbuddy_chat"],
                                       "reasons": [], "unavailable": []})
            self.assertTrue(out["ok"])
            self.assertEqual(out["backend"], "workbuddy_chat")

            arch = _arch(out, run_id="r-fallback")
            trace_arch(td, arch)
            rows = _rows(td)
            self.assertEqual(rows["backend|local_llm"]["n"], 1)
            self.assertEqual(rows["backend|local_llm"]["ok"], 0,
                             "失败尝试不能被整次 pass 改写成成功")
            self.assertEqual(rows["backend|workbuddy_chat"]["n"], 1)
            self.assertEqual(rows["backend|workbuddy_chat"]["ok"], 1)

    def test_legacy_arch_without_marker_still_records_backend(self):
        with tempfile.TemporaryDirectory() as td:
            arch = {"run_id": "legacy1", "task": "x", "status": "pass",
                    "ms": 120,
                    "engine": {"name": "dgtf_native", "backend": "remote",
                               "meta": {"orchestration_plan": {
                                   "mode": "native", "backends": ["remote"]}}},
                    "attempts": [{"backend": "remote", "ok": True}]}
            trace_arch(td, arch)
            rows = _rows(td)
            self.assertEqual(rows["backend|remote"]["n"], 1)
            self.assertEqual(rows["backend|remote"]["ok"], 1)
            self.assertEqual(rows["arch|native"]["n"], 1)


class TestCircuitClassPreserved(unittest.TestCase):
    def test_failing_backends_preserves_other_task_class(self):
        with tempfile.TemporaryDirectory() as td:
            from dgtf_engine.sa.arch.action_runtime import failing_backends
            st = ActionStats(td)
            for _ in range(5):
                st.record("backend_class", "remote|chat", False, 1000)
            first = failing_backends(td, min_n=4, max_success=0.35,
                                     task_cls="chat")
            self.assertIn("remote", first)
            chat_rec = json.loads(
                (Path(td) / "dgtf_memory" / "sa_feedback"
                 / "backend_circuit.json").read_text(encoding="utf-8")
            )["backends"]["chat|remote"].copy()
            opened_at = chat_rec["opened_at"]

            # 换一类失败；chat 的既有冷却/opened_at 必须保留
            for _ in range(5):
                st.record("backend_class", "remote|tool", False, 1000)
            second = failing_backends(td, min_n=4, max_success=0.35,
                                      task_cls="tool")
            self.assertIn("remote", second)
            books = json.loads(
                (Path(td) / "dgtf_memory" / "sa_feedback"
                 / "backend_circuit.json").read_text(encoding="utf-8")
            )["backends"]
            self.assertIn("chat|remote", books)
            self.assertEqual(books["chat|remote"]["opened_at"], opened_at)
            self.assertIn("tool|remote", books)
            self.assertEqual(books["tool|remote"]["state"], "open")


class TestHedgeNegativeCache(unittest.TestCase):
    def setUp(self):
        bd.reset_negative_cache()

    def tearDown(self):
        bd.reset_negative_cache()

    def _reg(self, *bs):
        r = bd.BackendRegistry()
        for b in bs:
            r.register(b)
        return r

    def test_slow_partner_placeholder_not_negative_cached(self):
        with tempfile.TemporaryDirectory() as td:
            p1 = _B("local_llm", delay=0.10)
            p2 = _B("workbuddy_chat", delay=0.35)
            out = bd.dispatch(
                "你好",
                {"root": td, "task_class": "chat", "hedge_after_ms": 20,
                 "ignore_dispatch_cache": True,
                 "ignore_negative_cache": False},
                self._reg(p1, p2),
                planned={"chain": ["local_llm", "workbuddy_chat"],
                         "reasons": [], "unavailable": []})
            self.assertTrue(out["ok"])
            self.assertEqual(out["backend"], "local_llm")
            partner = {a["backend"]: a for a in out["attempts"]}.get(
                "workbuddy_chat") or {}
            self.assertEqual(partner.get("note"), "hedged_out")
            self.assertFalse(
                bd.negative_blocked(td, "workbuddy_chat", "chat", task="你好"),
                "仍在跑只是慢的 partner 不能被写成失败负缓存")
            time.sleep(0.4)

    def test_slow_primary_placeholder_not_negative_cached(self):
        with tempfile.TemporaryDirectory() as td:
            p1 = _B("local_llm", delay=0.35)
            p2 = _B("workbuddy_chat", delay=0.01, answer="fast")
            out = bd.dispatch(
                "你好",
                {"root": td, "task_class": "chat", "hedge_after_ms": 20,
                 "ignore_dispatch_cache": True},
                self._reg(p1, p2),
                planned={"chain": ["local_llm", "workbuddy_chat"],
                         "reasons": [], "unavailable": []})
            self.assertEqual(out["backend"], "workbuddy_chat")
            self.assertFalse(
                bd.negative_blocked(td, "local_llm", "chat", task="你好"),
                "hedged_out 占位不是真实失败")
            time.sleep(0.4)

    def test_hedge_respects_negative_cache_for_primary(self):
        with tempfile.TemporaryDirectory() as td:
            p1 = _B("local_llm", ok=False)
            p2 = _B("workbuddy_chat", ok=True)
            reg = self._reg(p1, p2)
            planned = {"chain": ["local_llm", "workbuddy_chat"],
                       "reasons": [], "unavailable": []}
            ctx = {"root": td, "task_class": "chat",
                   "ignore_dispatch_cache": True}
            first = bd.dispatch("你好", ctx, reg, planned=planned)
            self.assertTrue(first["ok"])
            self.assertEqual((p1.calls, p2.calls), (1, 1))
            self.assertTrue(
                bd.negative_blocked(td, "local_llm", "chat", task="你好"))

            second = bd.dispatch("你好", dict(ctx, hedge_after_ms=10),
                                 reg, planned=planned)
            self.assertTrue(second["ok"])
            self.assertEqual(p1.calls, 1,
                             "负缓存期主后端不得被 hedge 绕过重打")
            self.assertEqual(p2.calls, 2)
            notes = {a["backend"]: a["note"] for a in second["attempts"]}
            self.assertEqual(notes.get("local_llm"), "negative_cache_open")
            self.assertEqual(second["backend"], "workbuddy_chat")


class TestVersion(unittest.TestCase):
    def test_semver_ge(self):
        from dgtf_engine.sa.version import SEMVER, VERSION
        self.assertGreaterEqual(
            tuple(int(x) for x in SEMVER.split(".")), (0, 16, 11))
        self.assertRegex(VERSION, r"^V\d+\.\d+\.\d+$")


if __name__ == "__main__":
    unittest.main()
