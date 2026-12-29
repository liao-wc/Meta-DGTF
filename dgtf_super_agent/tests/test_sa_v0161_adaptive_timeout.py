# -*- coding: utf-8 -*-
"""SA V0.16.1 判据：统计驱动的自适应超时 + dispatch 熔断兜底。

覆盖：
  A：backend_timeout_s（显式权威 / 默认档 / 历史延迟 3× 夹 10~180s / n<3 忽略）；
  B：dispatch attempt 落 timeout_s，且按后端取超时；
  C：dispatch 对 planned 链里熔断冷却中的后端也跳过（ignore_circuit 可放行）；
  D：版本 0.16.1。
"""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from dgtf_engine.sa import backend_dispatch as bd
from dgtf_engine.sa import backend_router as br


def _write_stats(root, rows):
    p = Path(root) / "dgtf_memory" / "sa_feedback"
    p.mkdir(parents=True, exist_ok=True)
    (p / "action_stats.json").write_text(
        json.dumps({"schema": "dgtf.sa.action_stats.v1", "rows": rows}),
        encoding="utf-8")


class _B:
    def __init__(self, name, kind=bd.KIND_CHAT, cost=bd.COST_LOCAL, quality=4):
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


class TestTimeoutPolicy(unittest.TestCase):
    def test_explicit_and_defaults(self):
        self.assertEqual(br.backend_timeout_s(
            "local_llm", {"backend_timeout_s": 33}, stats={}), 33.0)
        self.assertEqual(br.backend_timeout_s(
            "local_llm", {"backend_timeout_s": 0.2}, stats={}), 1.0)
        self.assertEqual(br.backend_timeout_s("local_llm", {}, stats={}), 60.0)
        self.assertEqual(br.backend_timeout_s("deepseek_web", {}, stats={}), 75.0)
        self.assertEqual(br.backend_timeout_s("engine", {}, stats={}), 180.0)
        self.assertEqual(br.backend_timeout_s("no_such", {}, stats={}), 90.0)

    def test_stats_adaptive_clamps(self):
        self.assertEqual(br.backend_timeout_s(
            "local_llm", {}, stats={"local_llm": {"n": 5, "avg_ms": 5000}}), 15.0)
        self.assertEqual(br.backend_timeout_s(
            "local_llm", {}, stats={"local_llm": {"n": 2, "avg_ms": 5000}}), 60.0)
        self.assertEqual(br.backend_timeout_s(
            "local_llm", {}, stats={"local_llm": {"n": 9, "avg_ms": 1000}}), 10.0)
        self.assertEqual(br.backend_timeout_s(
            "local_llm", {}, stats={"local_llm": {"n": 9, "avg_ms": 100}}), 60.0)
        self.assertEqual(br.backend_timeout_s(
            "local_llm", {}, stats={"local_llm": {"n": 9, "avg_ms": 100000}}), 180.0)

    def test_stats_file_reader(self):
        with tempfile.TemporaryDirectory() as td:
            _write_stats(td, {"backend|local_llm": {"n": 4, "ok": 3,
                                                    "latency_ms": 4000}})
            st = br.backend_stats(td)
            self.assertEqual(st["local_llm"]["n"], 4)
            self.assertAlmostEqual(st["local_llm"]["ok_rate"], 0.75)
            self.assertEqual(br.backend_timeout_s("local_llm", {}, root=td), 12.0)


class TestDispatchTimeoutAndCircuit(unittest.TestCase):
    def test_dispatch_records_timeout_s_from_stats(self):
        with tempfile.TemporaryDirectory() as td:
            _write_stats(td, {"backend|local_llm": {"n": 5, "ok": 5,
                                                    "latency_ms": 5000}})
            reg = bd.BackendRegistry()
            reg.register(_B("local_llm"))
            seen = {}

            def fake_run(b, task, ctx, emit, timeout_s):
                seen["timeout"] = timeout_s
                return bd.BackendResult(True, answer="ok", note="fake"), ""

            with mock.patch.object(bd, "_run_backend_with_timeout",
                                   side_effect=fake_run):
                out = bd.dispatch("你好", {"root": td, "backend": "local_llm"},
                                  reg)
            self.assertTrue(out["ok"])
            self.assertEqual(seen["timeout"], 15.0)
            self.assertEqual(out["attempts"][0]["timeout_s"], 15.0)

    def test_dispatch_skips_circuit_open_backend(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "dgtf_memory" / "sa_feedback"
            p.mkdir(parents=True, exist_ok=True)
            (p / "backend_circuit.json").write_text(json.dumps({
                "schema": "dgtf.sa.backend_circuit.v1",
                "backends": {"chat|local_llm": {
                    "state": "open", "opened_at": 1,
                    "next_probe_at": 9e12}}}), encoding="utf-8")
            stub = _B("local_llm")
            reg = bd.BackendRegistry()
            reg.register(stub)
            planned = {"chain": ["local_llm"], "reasons": [],
                       "unavailable": []}
            out = bd.dispatch("你好", {"root": td}, reg, planned=planned)
            self.assertFalse(out["ok"])
            self.assertEqual(stub.calls, 0)
            self.assertEqual(out["attempts"][0]["note"], "circuit_open")

            out2 = bd.dispatch("你好", {"root": td, "ignore_circuit": True},
                               reg, planned=planned)
            self.assertTrue(out2["ok"])
            self.assertEqual(stub.calls, 1)


class TestVersion(unittest.TestCase):
    def test_semver(self):
        from dgtf_engine.sa.version import SEMVER, VERSION
        self.assertGreaterEqual(tuple(int(x) for x in SEMVER.split(".")), (0, 16, 1))
        self.assertRegex(VERSION, r"^V\d+\.\d+\.\d+$")


if __name__ == "__main__":
    unittest.main()
