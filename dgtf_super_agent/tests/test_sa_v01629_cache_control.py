# -*- coding: utf-8 -*-
"""SA V0.16.29 判据：SA 缓存观测/清理控制（App 2.16.666）。

覆盖：
  A：clear_cache_targets 只清当前进程 dispatch/negative；target=dispatch 不动
     负缓存，target=negative 不动 dispatch；both/all 两者清；bad_target 拒绝；
  B：GET /api/sa/cache 扩展 dispatch/negative 只读快照；POST /api/sa/cache/clear
     走 _guard(mutate=True) + clear_cache_targets；
  C：App 版本 ≥ 2.16.666 且有发布说明 / 缓存串；SA 版本 ≥ 0.16.29。
"""
from __future__ import annotations

import json
import re
import tempfile
import unittest
from pathlib import Path

from dgtf_engine.sa import backend_dispatch as bd

ROOT = Path(__file__).resolve().parents[2]


class TestClearCacheTargets(unittest.TestCase):
    def setUp(self):
        self.td = Path(tempfile.mkdtemp())
        self._old_cfg = bd._SA_CFG_FILE
        self._old_cache = bd._DISP_CACHE
        bd._SA_CFG_FILE = None
        bd._DISP_CACHE = None
        bd.reset_sa_config_cache()
        bd.reset_negative_cache()

    def tearDown(self):
        bd._SA_CFG_FILE = self._old_cfg
        bd._DISP_CACHE = self._old_cache
        bd.reset_sa_config_cache()
        bd.reset_negative_cache()

    def _seed(self):
        bd.reset_dispatch_cache(ttl_s=5)
        bd._neg_fail(self.td, "remote", "chat", 60, task="t")

    def test_dispatch_only_keeps_negative(self):
        self._seed()
        out = bd.clear_cache_targets("dispatch", self.td)
        self.assertTrue(out["ok"])
        self.assertEqual(out["cleared"], ["dispatch"])
        self.assertFalse(out["dispatch_cache"]["initialized"])
        self.assertGreaterEqual(out["negative_cache"]["active"], 1)

    def test_negative_only_keeps_dispatch(self):
        self._seed()
        out = bd.clear_cache_targets("negative", self.td)
        self.assertTrue(out["ok"])
        self.assertEqual(out["cleared"], ["negative"])
        self.assertTrue(out["dispatch_cache"]["initialized"],
                        "只清负缓存不应清 dispatch 缓存")
        self.assertEqual(out["negative_cache"]["size"], 0)

    def test_both_and_bad_target(self):
        self._seed()
        out = bd.clear_cache_targets("both", self.td)
        self.assertTrue(out["ok"])
        self.assertEqual(out["cleared"], ["dispatch", "negative"])
        self.assertFalse(out["dispatch_cache"]["initialized"])
        self.assertEqual(out["negative_cache"]["size"], 0)
        bad = bd.clear_cache_targets("nope", self.td)
        self.assertFalse(bad["ok"])
        self.assertEqual(bad["error"], "bad_target")


class TestServerContract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.src = (ROOT / "dgtf_app" / "server.py").read_text(encoding="utf-8")

    def test_get_cache_extended(self):
        i = self.src.index('if p == "/api/sa/cache":')
        seg = self.src[i:i + 1700]
        self.assertIn("dispatch_cache_snapshot as _dcs", seg)
        self.assertIn("negative_cache_snapshot as _ncs", seg)
        self.assertIn('"dispatch": _dcs()', seg)
        self.assertIn('"negative": _ncs(', seg)
        self.assertIn('"cache": _cache_report()', seg)

    def test_clear_route_guard_and_call(self):
        self.assertIn('if p == "/api/sa/cache/clear":', self.src)
        i = self.src.index('if p == "/api/sa/cache/clear":')
        seg = self.src[i:i + 900]
        self.assertIn("if not self._guard(mutate=True):", seg)
        self.assertIn("clear_cache_targets as _clear_caches", seg)
        self.assertIn("_cc_t", seg)


class TestVersions(unittest.TestCase):
    def test_app_version_release(self):
        src = (ROOT / "dgtf_app" / "server.py").read_text(encoding="utf-8")
        m = re.search(r'APP_VERSION\s*=\s*"(\d+\.\d+\.\d+)"', src)
        self.assertIsNotNone(m)
        self.assertGreaterEqual(tuple(int(x) for x in m.group(1).split(".")),
                                (2, 16, 666))
        self.assertTrue((ROOT / "docs" / "releases"
                         / ("app-V%s.md" % m.group(1))).is_file())
        idx = (ROOT / "dgtf_app" / "static" / "index.html").read_text(
            encoding="utf-8")
        self.assertIn(m.group(1) + "-release", idx)

    def test_sa_version(self):
        from dgtf_engine.sa.version import SEMVER, VERSION
        self.assertGreaterEqual(
            tuple(int(x) for x in SEMVER.split(".")), (0, 16, 29))
        self.assertRegex(VERSION, r"^V\d+\.\d+\.\d+$")


if __name__ == "__main__":
    unittest.main()
