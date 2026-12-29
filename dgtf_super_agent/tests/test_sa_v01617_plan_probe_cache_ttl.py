# -*- coding: utf-8 -*-
"""SA V0.16.17 判据：plan() 探测最小化 + dispatch 缓存 TTL 热更新 + 负缓存有界。

覆盖：
  A：被 exclude / 熔断 / 低余额付费 / dry-run 的后端不调用 available()；
     显式 backend 只探测目标后端；正常路径仍探测并记录不可用原因；
  B：dispatch 缓存 TTL 随 env/配置（mtime 变化）热替换；显式
     reset_dispatch_cache(ttl_s) 不被自动刷新覆盖；
  C：负缓存超过 _NEG_CACHE_MAX 时淘汰最早到期键，保留最新键；
  D：版本 ≥ 0.16.17。
"""
from __future__ import annotations

import json
import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from dgtf_engine.sa import backend_dispatch as bd


class _Probe:
    def __init__(self, name, kind=bd.KIND_CHAT, cost=bd.COST_LOCAL,
                 quality=4):
        self.name = name
        self.kind = kind
        self.cost = cost
        self.quality = quality
        self.capabilities = ("chat",)
        self.avail_calls = 0
        self.available_ok = True

    def available(self, ctx):
        self.avail_calls += 1
        return (self.available_ok, "" if self.available_ok else "stub_down")


def _reg(*bs):
    r = bd.BackendRegistry()
    for b in bs:
        r.register(b)
    return r


def _write_circuit(root, books):
    p = Path(root) / "dgtf_memory" / "sa_feedback"
    p.mkdir(parents=True, exist_ok=True)
    (p / "backend_circuit.json").write_text(
        json.dumps({"schema": "dgtf.sa.backend_circuit.v1",
                    "backends": books}), encoding="utf-8")


class TestPlanProbeMinimization(unittest.TestCase):
    def test_excluded_backend_not_probed(self):
        a = _Probe("local_llm")
        b = _Probe("remote", kind=bd.KIND_HYBRID, cost=bd.COST_PAID, quality=5)
        p = bd.plan("你好", {"exclude_backends": ["local_llm"]},
                    _reg(a, b))
        self.assertEqual(a.avail_calls, 0)
        self.assertEqual(b.avail_calls, 1)
        self.assertNotIn("local_llm", p["chain"])
        why = {u["name"]: u["why"] for u in p["unavailable"]}
        self.assertEqual(why.get("local_llm"), "excluded_by_ctx")

    def test_circuit_open_backend_not_probed(self):
        with tempfile.TemporaryDirectory() as td:
            _write_circuit(td, {"chat|local_llm": {
                "state": "open", "opened_at": 1, "next_probe_at": 9e12}})
            a = _Probe("local_llm")
            b = _Probe("remote", kind=bd.KIND_HYBRID, cost=bd.COST_PAID,
                       quality=5)
            p = bd.plan("你好", {"root": td}, _reg(a, b))
            self.assertEqual(a.avail_calls, 0, "熔断中不应探测 available")
            self.assertEqual(b.avail_calls, 1)
            self.assertNotIn("local_llm", p["chain"])
            why = {u["name"]: u["why"] for u in p["unavailable"]}
            self.assertIn("熔断", why.get("local_llm", ""))

    def test_low_balance_paid_backend_not_probed(self):
        free = _Probe("free_chat", cost=bd.COST_FREE)
        paid = _Probe("paid_chat", cost=bd.COST_PAID, quality=5)
        p = bd.plan("你好", {"low_balance": True}, _reg(free, paid))
        self.assertEqual(paid.avail_calls, 0, "低余额付费后端不应探测")
        self.assertEqual(free.avail_calls, 1)
        self.assertNotIn("paid_chat", p["chain"])
        self.assertIn("free_chat", p["chain"])

    def test_dry_run_probes_none(self):
        a = _Probe("local_llm")
        b = _Probe("remote", kind=bd.KIND_HYBRID, cost=bd.COST_PAID)
        d = _Probe("dry", kind=bd.KIND_HYBRID, cost=bd.COST_FREE)
        p = bd.plan("你好", {"dry_run": True}, _reg(a, b, d))
        self.assertEqual(p["chain"], ["dry"])
        self.assertEqual((a.avail_calls, b.avail_calls, d.avail_calls),
                         (0, 0, 0), "dry_run 不应触发任何后端探测")

    def test_explicit_only_probes_target(self):
        a = _Probe("a")
        b = _Probe("b")
        c = _Probe("c")
        p = bd.plan("你好", {"backend": "b"}, _reg(a, b, c))
        self.assertEqual(p["chain"], ["b"])
        self.assertEqual((a.avail_calls, b.avail_calls, c.avail_calls),
                         (0, 1, 0), "显式后端只探测目标")

    def test_normal_path_still_probes_and_reports_unavailable(self):
        a = _Probe("local_llm")
        a.available_ok = False
        b = _Probe("remote", kind=bd.KIND_HYBRID, cost=bd.COST_PAID)
        p = bd.plan("你好", {}, _reg(a, b))
        self.assertEqual(a.avail_calls, 1)
        self.assertEqual(p["chain"], ["remote"])
        self.assertIn({"name": "local_llm", "why": "stub_down"},
                      p["unavailable"])


class TestDispatchCacheTtl(unittest.TestCase):
    def setUp(self):
        self._old_cfg = bd._SA_CFG_FILE
        self._old_cache = bd._DISP_CACHE
        self._old_env = os.environ.get("DGTF_SA_DISPATCH_CACHE_TTL")
        os.environ.pop("DGTF_SA_DISPATCH_CACHE_TTL", None)
        bd._DISP_CACHE = None
        bd._SA_CFG_FILE = None
        bd.reset_sa_config_cache()

    def tearDown(self):
        bd._SA_CFG_FILE = self._old_cfg
        bd._DISP_CACHE = self._old_cache
        if self._old_env is None:
            os.environ.pop("DGTF_SA_DISPATCH_CACHE_TTL", None)
        else:
            os.environ["DGTF_SA_DISPATCH_CACHE_TTL"] = self._old_env
        bd.reset_sa_config_cache()

    def test_ttl_hot_reloads_from_config(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "cfg.yaml"
            p.write_text("sa:\n  dispatch_cache: true\n"
                         "  dispatch_cache_ttl_s: 45\n", encoding="utf-8")
            bd._SA_CFG_FILE = str(p)
            bd.reset_sa_config_cache()
            c1 = bd._dispatch_cache()
            self.assertEqual(c1.ttl_s, 45.0)
            p.write_text("sa:\n  dispatch_cache: true\n"
                         "  dispatch_cache_ttl_s: 15\n", encoding="utf-8")
            os.utime(p, (p.stat().st_atime, p.stat().st_mtime + 5))
            bd.reset_sa_config_cache()
            c2 = bd._dispatch_cache()
            self.assertEqual(c2.ttl_s, 15.0, "配置 TTL 变化应热更新")
            self.assertIsNot(c2, c1)

    def test_explicit_reset_ttl_wins_over_config_changes(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "cfg.yaml"
            p.write_text("sa:\n  dispatch_cache_ttl_s: 45\n",
                         encoding="utf-8")
            bd._SA_CFG_FILE = str(p)
            bd.reset_sa_config_cache()
            bd.reset_dispatch_cache(ttl_s=7)
            p.write_text("sa:\n  dispatch_cache_ttl_s: 25\n",
                         encoding="utf-8")
            os.utime(p, (p.stat().st_atime, p.stat().st_mtime + 5))
            bd.reset_sa_config_cache()
            self.assertEqual(bd._dispatch_cache().ttl_s, 7.0,
                             "显式 TTL 不被自动刷新覆盖")

    def test_env_ttl_overrides_and_reverts(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "cfg.yaml"
            p.write_text("sa:\n  dispatch_cache_ttl_s: 33\n",
                         encoding="utf-8")
            bd._SA_CFG_FILE = str(p)
            bd.reset_sa_config_cache()
            os.environ["DGTF_SA_DISPATCH_CACHE_TTL"] = "9"
            self.assertEqual(bd._dispatch_cache().ttl_s, 9.0)
            os.environ.pop("DGTF_SA_DISPATCH_CACHE_TTL", None)
            self.assertEqual(bd._dispatch_cache().ttl_s, 33.0)


class TestNegativeCacheBound(unittest.TestCase):
    def setUp(self):
        bd.reset_negative_cache()

    def tearDown(self):
        bd.reset_negative_cache()

    def test_oldest_entries_evicted_at_cap(self):
        with mock.patch.object(bd, "_NEG_CACHE_MAX", 3):
            # 固定时钟让到期时间有确定顺序
            for i in range(5):
                with mock.patch("time.time", return_value=100.0 + i):
                    bd._neg_fail("root", "local_llm", "chat", 30,
                                 task="t%d" % i)
            self.assertEqual(len(bd._NEG_CACHE), 3)
            # 最新 3 个保留，最早 2 个淘汰
            for i in (2, 3, 4):
                self.assertTrue(bd.negative_blocked(
                    "root", "local_llm", "chat", now=105.0,
                    task="t%d" % i), i)
            for i in (0, 1):
                self.assertFalse(bd.negative_blocked(
                    "root", "local_llm", "chat", now=105.0,
                    task="t%d" % i), i)

    def test_expired_entries_pruned_on_insert(self):
        with mock.patch("time.time", return_value=100.0):
            bd._neg_fail("root", "local_llm", "chat", 5, task="old")
        with mock.patch("time.time", return_value=200.0):
            bd._neg_fail("root", "local_llm", "chat", 30, task="new")
        self.assertEqual(len(bd._NEG_CACHE), 1)
        self.assertTrue(bd.negative_blocked(
            "root", "local_llm", "chat", now=201.0, task="new"))
        self.assertFalse(bd.negative_blocked(
            "root", "local_llm", "chat", now=201.0, task="old"))


class TestVersion(unittest.TestCase):
    def test_semver_ge(self):
        from dgtf_engine.sa.version import SEMVER, VERSION
        self.assertGreaterEqual(
            tuple(int(x) for x in SEMVER.split(".")), (0, 16, 17))
        self.assertRegex(VERSION, r"^V\d+\.\d+\.\d+$")


if __name__ == "__main__":
    unittest.main()
