# -*- coding: utf-8 -*-
"""SA V0.16.3 判据：统计健康位进同档排序 + DSH 可用性探测短缓存。

覆盖：
  A：DSHBackend.available 15s 缓存（第二次不再探测；过期重探；force_probe）；
  B：plan 同档 tie-break：成功率高/延迟低的后端优先；n<3 不参与；
  C：版本 0.16.3。
"""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from dgtf_engine.sa import backend_dispatch as bd
from dgtf_engine.sa import backend_impls as bi


class TestDshAvailabilityCache(unittest.TestCase):
    def setUp(self):
        self._old = dict(bi._DSH_AVAIL)
        bi._DSH_AVAIL.update({"ts": 0.0, "ok": False,
                              "why": "DSH RPC 不可用（快速跳过）"})

    def tearDown(self):
        bi._DSH_AVAIL.clear()
        bi._DSH_AVAIL.update(self._old)

    def test_cache_avoids_repeated_probe(self):
        b = bi.DSHBackend()
        calls = {"av": 0, "he": 0}

        def av(timeout=2):
            calls["av"] += 1
            return True

        def he(timeout=4.0):
            calls["he"] += 1
            return True

        with mock.patch("dgtf_engine.sa.dsh_client.available", av), \
             mock.patch("dgtf_engine.sa.dsh_client.healthy", he), \
             mock.patch("time.time", side_effect=[1000.0, 1000.0,
                                                 1020.0, 1020.0]):
            ok1, _ = b.available({})
            ok2, _ = b.available({})
            self.assertTrue(ok1 and ok2)
            self.assertEqual((calls["av"], calls["he"]), (1, 1))
            ok3, _ = b.available({})
            self.assertTrue(ok3)
            self.assertEqual((calls["av"], calls["he"]), (2, 2))

    def test_force_probe_bypasses_cache(self):
        b = bi.DSHBackend()
        calls = {"n": 0}

        def av(timeout=2):
            calls["n"] += 1
            return False

        with mock.patch("dgtf_engine.sa.dsh_client.available", av), \
             mock.patch("time.time", return_value=2000.0):
            ok, why = b.available({})
            self.assertFalse(ok)
            self.assertIn("DSH", why)
            b.available({})
            self.assertEqual(calls["n"], 1)
            b.available({"force_probe": True})
            self.assertEqual(calls["n"], 2)


class _C:
    def __init__(self, name):
        self.name = name
        self.kind = bd.KIND_CHAT
        self.cost = bd.COST_LOCAL
        self.quality = 4

    def available(self, ctx):
        return True, ""

    def run(self, task, ctx=None, emit=None):
        return bd.BackendResult(True, answer="ok", note="stub")


def _stats(root, rows):
    p = Path(root) / "dgtf_memory" / "sa_feedback"
    p.mkdir(parents=True, exist_ok=True)
    (p / "action_stats.json").write_text(
        json.dumps({"schema": "dgtf.sa.action_stats.v1", "rows": rows}),
        encoding="utf-8")


class TestStatsTieBreak(unittest.TestCase):
    def _reg(self):
        r = bd.BackendRegistry()
        r.register(_C("a"))
        r.register(_C("b"))
        return r

    def test_health_breaks_tie(self):
        with tempfile.TemporaryDirectory() as td:
            p0 = bd.plan("你好", {"root": td, "budget_mode": "balanced"},
                         self._reg())
            self.assertEqual(p0["chosen"], "a")
            _stats(td, {
                "backend|a": {"n": 5, "ok": 1, "latency_ms": 20000},
                "backend|b": {"n": 5, "ok": 5, "latency_ms": 4000},
            })
            p1 = bd.plan("你好", {"root": td, "budget_mode": "balanced"},
                         self._reg())
            self.assertEqual(p1["chosen"], "b")

    def test_small_sample_ignored(self):
        with tempfile.TemporaryDirectory() as td:
            _stats(td, {
                "backend|a": {"n": 2, "ok": 0, "latency_ms": 99999},
                "backend|b": {"n": 2, "ok": 2, "latency_ms": 1},
            })
            p = bd.plan("你好", {"root": td, "budget_mode": "balanced"},
                        self._reg())
            self.assertEqual(p["chosen"], "a")


class TestVersion(unittest.TestCase):
    def test_semver(self):
        from dgtf_engine.sa.version import SEMVER, VERSION
        self.assertGreaterEqual(tuple(int(x) for x in SEMVER.split(".")), (0, 16, 3))
        self.assertRegex(VERSION, r"^V\d+\.\d+\.\d+$")


if __name__ == "__main__":
    unittest.main()
