# -*- coding: utf-8 -*-
"""SA V0.16.9 判据：多后端效率开关接入 dgtf_config.yaml sa 段。

覆盖：
  A：sa_config 读 sa 段、缺文件返回 {}、按 mtime 失效重读；
  B：hedge_after_ms 优先级 ctx > env > 配置 > 0；
  C：dispatch_cache 优先级 ctx False/True > env > 配置；TTL 走配置；
  D：record_stats 配置可关闭默认开启，但不能绕过「ctx 带 root」护栏；
  E：record_feedback 配置可单独关闭（stats 仍写）；
  F：仓库 dgtf_config.yaml 含 sa 段六个键 + App 参数标签覆盖；
  G：版本 ≥ 0.16.9。
"""
from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from dgtf_engine.sa import backend_dispatch as bd
from dgtf_engine.sa.feedback_memory import FeedbackMemory


class _B:
    def __init__(self, name, ok=True, note="stub"):
        self.name = name
        self.kind = bd.KIND_CHAT
        self.cost = bd.COST_LOCAL
        self.quality = 4
        self.ok = ok
        self.note = note

    def available(self, ctx):
        return True, ""

    def run(self, task, ctx=None, emit=None):
        return bd.BackendResult(self.ok, answer="ok" if self.ok else "",
                                note=self.note)


def _planned(*chain):
    return {"chain": list(chain), "reasons": [], "unavailable": []}


def _stats_rows(root):
    p = Path(root) / "dgtf_memory" / "sa_feedback" / "action_stats.json"
    if not p.is_file():
        return {}
    return json.loads(p.read_text(encoding="utf-8")).get("rows") or {}


class _CfgCase(unittest.TestCase):
    def setUp(self):
        self._old_file = bd._SA_CFG_FILE
        self._old_disp = bd._DISP_CACHE
        bd._SA_CFG_FILE = None
        bd._DISP_CACHE = None
        bd.reset_sa_config_cache()
        bd.reset_negative_cache()

    def tearDown(self):
        bd._SA_CFG_FILE = self._old_file
        bd._DISP_CACHE = self._old_disp
        bd.reset_sa_config_cache()
        bd.reset_negative_cache()

    def _use_cfg(self, text):
        import tempfile as _tf
        self._td = _tf.TemporaryDirectory()
        self.addCleanup(self._td.cleanup)
        p = Path(self._td.name) / "cfg.yaml"
        p.write_text(text, encoding="utf-8")
        bd._SA_CFG_FILE = str(p)
        bd.reset_sa_config_cache()
        return p


class TestSaConfig(_CfgCase):
    def test_read_section_and_mtime_reload(self):
        p = self._use_cfg("sa:\n  hedge_after_ms: 300\n")
        self.assertEqual(bd.sa_config().get("hedge_after_ms"), 300)
        p.write_text("sa:\n  hedge_after_ms: 700\n", encoding="utf-8")
        os.utime(p, (p.stat().st_atime, p.stat().st_mtime + 5))
        bd.reset_sa_config_cache()
        self.assertEqual(bd.sa_config().get("hedge_after_ms"), 700)

        bd._SA_CFG_FILE = str(Path(self._td.name) / "missing.yaml")
        bd.reset_sa_config_cache()
        self.assertEqual(bd.sa_config(), {})

    def test_hedge_precedence(self):
        self._use_cfg("sa:\n  hedge_after_ms: 300\n")
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("DGTF_SA_HEDGE_MS", None)
            self.assertAlmostEqual(bd._hedge_after_s({}), 0.3)
        with mock.patch.dict(os.environ, {"DGTF_SA_HEDGE_MS": "100"}):
            self.assertAlmostEqual(bd._hedge_after_s({}), 0.1)
            self.assertAlmostEqual(
                bd._hedge_after_s({"hedge_after_ms": 50}), 0.05)

    def test_dispatch_cache_cfg_and_override(self):
        self._use_cfg(
            "sa:\n  dispatch_cache: true\n  dispatch_cache_ttl_s: 45\n")
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("DGTF_SA_DISPATCH_CACHE", None)
            self.assertTrue(bd._dispatch_cache_eligible("你好", {}))
            self.assertFalse(bd._dispatch_cache_eligible(
                "你好", {"dispatch_cache": False}))
            self.assertFalse(bd._dispatch_cache_eligible(
                "你好", {"ignore_dispatch_cache": True}))
            with mock.patch.dict(os.environ,
                                 {"DGTF_SA_DISPATCH_CACHE": "0"}):
                self.assertFalse(bd._dispatch_cache_eligible("你好", {}))
            bd._DISP_CACHE = None
            self.assertEqual(bd._dispatch_cache().ttl_s, 45.0)

    def test_record_stats_cfg_disable_not_bypass_root(self):
        with tempfile.TemporaryDirectory() as td:
            reg = bd.BackendRegistry()
            reg.register(_B("local_llm"))
            self._use_cfg("sa:\n  record_stats: false\n")
            out = bd.dispatch("你好", {"root": td}, reg,
                              planned=_planned("local_llm"))
            self.assertTrue(out["ok"])
            self.assertEqual(_stats_rows(td), {})

            self._use_cfg("sa:\n  record_stats: true\n")
            bd.reset_negative_cache()
            bd.dispatch("你好", {"root": td}, reg,
                        planned=_planned("local_llm"))
            self.assertEqual(
                (_stats_rows(td).get("backend|local_llm") or {}).get("n"), 1)

            with mock.patch.object(bd, "_record_backend_stat") as spy:
                bd.reset_negative_cache()
                bd.dispatch("你好", {}, reg,
                            planned=_planned("local_llm"))
                self.assertEqual(spy.call_count, 0)

    def test_record_feedback_cfg_disable(self):
        with tempfile.TemporaryDirectory() as td:
            reg = bd.BackendRegistry()
            reg.register(_B("local_llm"))
            self._use_cfg(
                "sa:\n  record_stats: true\n  record_feedback: false\n")
            bd.dispatch("你好", {"root": td}, reg,
                        planned=_planned("local_llm"))
            self.assertEqual(
                (_stats_rows(td).get("backend|local_llm") or {}).get("n"), 1)
            self.assertEqual(len(FeedbackMemory(td).episodes()), 0)

    def test_repo_config_has_sa_keys_and_labels(self):
        bd._SA_CFG_FILE = None
        bd.reset_sa_config_cache()
        cfg = bd.sa_config()
        for k in ("hedge_after_ms", "dispatch_cache",
                  "dispatch_cache_ttl_s", "negative_ttl_s",
                  "record_stats", "record_feedback"):
            self.assertIn(k, cfg)
        import sys
        sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "dgtf_app"))
        import importlib
        prm = importlib.import_module("params")
        for k in ("sa.hedge_after_ms", "sa.dispatch_cache",
                  "sa.dispatch_cache_ttl_s", "sa.negative_ttl_s",
                  "sa.record_stats", "sa.record_feedback"):
            self.assertIn("（", prm.label_for(k))


class TestVersion(unittest.TestCase):
    def test_semver_ge(self):
        from dgtf_engine.sa.version import SEMVER, VERSION
        self.assertGreaterEqual(
            tuple(int(x) for x in SEMVER.split(".")), (0, 16, 9))
        self.assertRegex(VERSION, r"^V\d+\.\d+\.\d+$")


if __name__ == "__main__":
    unittest.main()
