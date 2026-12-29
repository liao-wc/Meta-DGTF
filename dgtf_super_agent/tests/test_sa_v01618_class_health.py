# -*- coding: utf-8 -*-
"""SA V0.16.18 判据：L2/L3 健康与超时按任务类统计，与 failing_backends 同口径。

覆盖：
  A：backend_stats(root, task_cls) 优先 backend_class|name|cls 行；该类无样本
     回退聚合；task_cls="" 保持聚合旧行为；
  B：plan 同档健康排序按当前任务类生效（chat 类选健康 chat 后端，tool 类
     不受 chat 类样本影响，回退聚合）；
  C：dispatch 的自适应超时使用 class 统计（不拿别的任务类的慢样本误设 180s）；
     无 class 行仍回退聚合；
  D：回归：v0163 仅聚合行的健康 tie-break 仍成立（由独立断言覆盖）；
  E：版本 ≥ 0.16.18。
"""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from dgtf_engine.sa import backend_dispatch as bd
from dgtf_engine.sa import backend_router as br


def _write(root, rows):
    p = Path(root) / "dgtf_memory" / "sa_feedback"
    p.mkdir(parents=True, exist_ok=True)
    (p / "action_stats.json").write_text(
        json.dumps({"schema": "dgtf.sa.action_stats.v1", "rows": rows}),
        encoding="utf-8")


class _B:
    def __init__(self, name, kind=bd.KIND_CHAT, cost=bd.COST_LOCAL,
                 quality=4):
        self.name = name
        self.kind = kind
        self.cost = cost
        self.quality = quality
        self.calls = 0

    def available(self, ctx):
        return True, ""

    def run(self, task, ctx=None, emit=None):
        self.calls += 1
        return bd.BackendResult(True, answer="ok", note="stub")


class TestBackendStatsTaskClass(unittest.TestCase):
    def test_class_rows_preferred_and_fallback(self):
        with tempfile.TemporaryDirectory() as td:
            _write(td, {
                "backend|a": {"n": 10, "ok": 10, "latency_ms": 1000},
                "backend|z": {"n": 10, "ok": 0, "latency_ms": 5000},
                "backend_class|a|chat": {"n": 10, "ok": 0, "latency_ms": 5000},
                "backend_class|z|chat": {"n": 10, "ok": 10, "latency_ms": 1000},
            })
            chat = br.backend_stats(td, task_cls="chat")
            self.assertEqual(chat["a"]["ok_rate"], 0.0)
            self.assertEqual(chat["z"]["ok_rate"], 1.0)
            self.assertEqual(chat["z"]["avg_ms"], 1000.0)
            # 未指定 task_cls：聚合旧行为
            agg = br.backend_stats(td)
            self.assertEqual(agg["a"]["ok_rate"], 1.0)
            self.assertEqual(agg["z"]["ok_rate"], 0.0)
            # 没有 tool 类样本：回退聚合
            tool = br.backend_stats(td, task_cls="tool")
            self.assertEqual(tool["a"]["ok_rate"], 1.0)
            self.assertEqual(tool["z"]["ok_rate"], 0.0)

    def test_partial_class_coverage_does_not_borrow_aggregate(self):
        with tempfile.TemporaryDirectory() as td:
            _write(td, {
                "backend|a": {"n": 10, "ok": 10, "latency_ms": 1000},
                "backend_class|a|chat": {"n": 1, "ok": 0, "latency_ms": 9000},
                "backend|z": {"n": 10, "ok": 0, "latency_ms": 5000},
            })
            chat = br.backend_stats(td, task_cls="chat")
            # a 有 chat 行（即便 n=1）→ 不用聚合；z 无 chat 行 → 回退聚合
            self.assertEqual(chat["a"]["n"], 1)
            self.assertEqual(chat["a"]["ok_rate"], 0.0)
            self.assertEqual(chat["z"]["ok_rate"], 0.0)


class TestPlanClassHealth(unittest.TestCase):
    def _reg(self):
        r = bd.BackendRegistry()
        r.register(_B("a_bad_chat", cost=bd.COST_LOCAL, quality=4))
        r.register(_B("z_good_chat", cost=bd.COST_LOCAL, quality=4))
        return r

    def test_chat_health_uses_chat_class(self):
        with tempfile.TemporaryDirectory() as td:
            _write(td, {
                # 聚合：a 看起来健康、z 看起来差
                "backend|a_bad_chat": {"n": 5, "ok": 5, "latency_ms": 1000},
                "backend|z_good_chat": {"n": 5, "ok": 0, "latency_ms": 8000},
                # chat 类：恰好相反
                "backend_class|a_bad_chat|chat": {
                    "n": 5, "ok": 0, "latency_ms": 8000},
                "backend_class|z_good_chat|chat": {
                    "n": 5, "ok": 5, "latency_ms": 1000},
            })
            p = bd.plan("你好", {"root": td, "budget_mode": "balanced"},
                        self._reg())
            self.assertEqual(p["chosen"], "z_good_chat",
                             "chat 任务应使用 chat 类健康位")

    def test_tool_health_falls_back_to_aggregate(self):
        with tempfile.TemporaryDirectory() as td:
            _write(td, {
                "backend|a_bad_chat": {"n": 5, "ok": 5, "latency_ms": 1000},
                "backend|z_good_chat": {"n": 5, "ok": 0, "latency_ms": 8000},
                "backend_class|a_bad_chat|chat": {
                    "n": 5, "ok": 0, "latency_ms": 8000},
                "backend_class|z_good_chat|chat": {
                    "n": 5, "ok": 5, "latency_ms": 1000},
            })
            p = bd.plan("读取 README 第一行",
                        {"root": td, "budget_mode": "balanced"}, self._reg())
            self.assertEqual(p["chosen"], "a_bad_chat",
                             "tool 类无样本时应回退聚合健康位")

    def test_class_stat_and_failing_backends_same_scope(self):
        with tempfile.TemporaryDirectory() as td:
            _write(td, {
                "backend|remote": {"n": 10, "ok": 5, "latency_ms": 1000},
                "backend_class|remote|chat": {
                    "n": 5, "ok": 5, "latency_ms": 1000},
                "backend_class|remote|tool": {
                    "n": 5, "ok": 0, "latency_ms": 1000},
            })
            from dgtf_engine.sa.arch.action_runtime import failing_backends
            self.assertNotIn("remote", failing_backends(
                td, min_n=4, max_success=0.35, task_cls="chat"))
            self.assertIn("remote", failing_backends(
                td, min_n=4, max_success=0.35, task_cls="tool"))
            self.assertEqual(br.backend_stats(td, "chat")["remote"]["ok_rate"],
                             1.0)


class TestDispatchClassTimeout(unittest.TestCase):
    def test_dispatch_timeout_uses_class_stats(self):
        with tempfile.TemporaryDirectory() as td:
            _write(td, {
                "backend|remote": {"n": 10, "ok": 10, "latency_ms": 100000},
                "backend_class|remote|chat": {
                    "n": 5, "ok": 5, "latency_ms": 1000},
            })
            reg = bd.BackendRegistry()
            reg.register(_B("remote", kind=bd.KIND_CHAT, cost=bd.COST_PAID,
                            quality=5))
            seen = {}

            def fake_run(b, task, ctx, emit, timeout_s):
                seen["timeout"] = timeout_s
                return bd.BackendResult(True, answer="ok", note="fake"), ""

            with mock.patch.object(bd, "_run_backend_with_timeout",
                                   side_effect=fake_run):
                out = bd.dispatch(
                    "你好",
                    {"root": td, "task_class": "chat",
                     "backend": "remote", "ignore_dispatch_cache": True},
                    reg)
            self.assertTrue(out["ok"])
            self.assertEqual(seen["timeout"], 10.0,
                             "chat 类应按 chat 延迟 1s×3=10s，不应用聚合 180s")
            self.assertEqual(out["attempts"][0]["timeout_s"], 10.0)

    def test_dispatch_timeout_falls_back_to_aggregate(self):
        with tempfile.TemporaryDirectory() as td:
            _write(td, {
                "backend|remote": {"n": 10, "ok": 10, "latency_ms": 100000},
            })
            reg = bd.BackendRegistry()
            reg.register(_B("remote", kind=bd.KIND_CHAT, cost=bd.COST_PAID,
                            quality=5))
            seen = {}

            def fake_run(b, task, ctx, emit, timeout_s):
                seen["timeout"] = timeout_s
                return bd.BackendResult(True, answer="ok", note="fake"), ""

            with mock.patch.object(bd, "_run_backend_with_timeout",
                                   side_effect=fake_run):
                bd.dispatch("你好",
                            {"root": td, "task_class": "chat",
                             "backend": "remote",
                             "ignore_dispatch_cache": True}, reg)
            self.assertEqual(seen["timeout"], 180.0)


class TestVersion(unittest.TestCase):
    def test_semver_ge(self):
        from dgtf_engine.sa.version import SEMVER, VERSION
        self.assertGreaterEqual(
            tuple(int(x) for x in SEMVER.split(".")), (0, 16, 18))
        self.assertRegex(VERSION, r"^V\d+\.\d+\.\d+$")


if __name__ == "__main__":
    unittest.main()
