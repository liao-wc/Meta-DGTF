# -*- coding: utf-8 -*-
"""SA V0.16.21 判据：熔断控制/状态口径 + ignore_circuit + 只读健康诊断。

覆盖：
  A：reset_circuit 支持 class 键与 task_cls 选择性复位；按后端清除所有 class 键；
     circuit_status 计算 active/blocked/expired/cooldown，过期 open 不再阻断且文件
     不被写脏；
  B：prepare_routing 尊重 ignore_circuit（自动熔断不再塞进 exclude_backends /
     误标 excluded_by_ctx）；默认路径 auto_circuit 标记保留，plan 原因可区分；
  C：sa_health_report 聚合 aggregate+task_class health / blocked / negative cache /
     dispatch cache（不懒建、不写文件）；
  D：版本 ≥ 0.16.21。
"""
from __future__ import annotations

import json
import tempfile
import time
import unittest
from pathlib import Path

from dgtf_engine.sa import app_context as ac
from dgtf_engine.sa import backend_dispatch as bd
from dgtf_engine.sa import backend_router as br
from dgtf_engine.sa.arch import action_runtime as ar


def _circuit_path(root):
    return Path(root) / "dgtf_memory" / "sa_feedback" / "backend_circuit.json"


def _write_circuit(root, books):
    p = _circuit_path(root)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"schema": "dgtf.sa.backend_circuit.v1",
                             "backends": books}), encoding="utf-8")
    return p


class _RegB:
    def __init__(self, name, kind, cost, quality, caps):
        self.name = name
        self.kind = kind
        self.cost = cost
        self.quality = quality
        self.capabilities = tuple(caps)

    def available(self, ctx):
        return True, ""


def _registry():
    r = bd.BackendRegistry()
    specs = {"local_llm": (bd.KIND_CHAT, bd.COST_LOCAL, 4),
             "remote": (bd.KIND_HYBRID, bd.COST_PAID, 5),
             "workbuddy_chat": (bd.KIND_CHAT, bd.COST_EXTERNAL, 4),
             "engine": (bd.KIND_TOOLS, bd.COST_LOCAL, 3)}
    for n, (kind, cost, q) in specs.items():
        r.register(_RegB(n, kind, cost, q,
                         ("chat",) if kind == bd.KIND_CHAT else ("chat", "tools")))
    return r


class TestCircuitControl(unittest.TestCase):
    def _seed_two_classes(self, td):
        st = ar.ActionStats(td)
        for _ in range(5):
            st.record("backend_class", "remote|chat", False, 1000)
            st.record("backend_class", "remote|tool", False, 1000)
        self.assertIn("remote", ar.failing_backends(td, task_cls="chat"))
        self.assertIn("remote", ar.failing_backends(td, task_cls="tool"))

    def test_reset_backend_clears_all_class_keys(self):
        with tempfile.TemporaryDirectory() as td:
            self._seed_two_classes(td)
            out = ar.reset_circuit(td, "remote")
            self.assertEqual(sorted(out.get("last_reset", {}).get("removed") or []),
                             ["chat|remote", "tool|remote"])
            self.assertEqual(br.circuit_blocked_names(td, "chat"), set())
            self.assertEqual(br.circuit_blocked_names(td, "tool"), set())

    def test_reset_backend_with_task_cls_selective(self):
        with tempfile.TemporaryDirectory() as td:
            self._seed_two_classes(td)
            out = ar.reset_circuit(td, "remote", task_cls="chat")
            self.assertEqual(out.get("last_reset", {}).get("removed"),
                             ["chat|remote"])
            self.assertEqual(br.circuit_blocked_names(td, "chat"), set())
            self.assertEqual(br.circuit_blocked_names(td, "tool"), {"remote"})

    def test_reset_all(self):
        with tempfile.TemporaryDirectory() as td:
            self._seed_two_classes(td)
            ar.reset_circuit(td)
            self.assertEqual(br.circuit_blocked_names(td, "chat"), set())
            self.assertEqual(br.circuit_blocked_names(td, "tool"), set())

    def test_circuit_status_active_expired_and_readonly(self):
        with tempfile.TemporaryDirectory() as td:
            now = time.time()
            p = _write_circuit(td, {
                "chat|a": {"state": "open", "next_probe_at": now + 100,
                           "opened_at": now - 10},
                "chat|b": {"state": "open", "next_probe_at": now - 10,
                           "opened_at": now - 110},
                "chat|c": {"state": "closed"},
            })
            before = p.read_text(encoding="utf-8")
            cs = ar.circuit_status(td, now=now)
            a, b, c = (cs["backends"][k] for k in ("chat|a", "chat|b", "chat|c"))
            self.assertTrue(a["active"] and a["blocked"])
            self.assertGreater(a["cooldown_remaining_s"], 90)
            self.assertFalse(b["active"] or b["blocked"])
            self.assertTrue(b["expired"])
            self.assertEqual(b["cooldown_remaining_s"], 0.0)
            self.assertFalse(c["active"])
            self.assertEqual(cs.get("active_count"), 1)
            self.assertEqual(br.circuit_blocked_names(td, "chat", now=now),
                             {"a"})
            self.assertEqual(p.read_text(encoding="utf-8"), before,
                             "circuit_status 只读，不得把 active 字段写回文件")


class TestPrepareRoutingIgnoreCircuit(unittest.TestCase):
    def _seed(self, td):
        st = ar.ActionStats(td)
        for _ in range(5):
            st.record("backend_class", "remote|chat", False, 500)
        # 触发 auto circuit 文件刷新（failing_backends 会写 open）
        ar.failing_backends(td, task_cls="chat")

    def test_ignore_circuit_prevents_auto_exclude(self):
        with tempfile.TemporaryDirectory() as td:
            self._seed(td)
            reg = _registry()
            ctx = ac.build_ctx({"ignore_circuit": True}, td, "r-ignore")
            out = ac.prepare_routing(ctx, "你好", td, reg, {})
            self.assertEqual(out.get("auto_circuit"), [])
            self.assertNotIn("remote", ctx.get("exclude_backends") or [])
            self.assertNotIn("remote", out.get("excluded") or [])
            p = bd.plan("你好", ctx, reg)
            self.assertIn("remote", p["chain"],
                          "ignore_circuit 后 remote 应可进入候选链")
            why = {u["name"]: u["why"] for u in p["unavailable"]}
            self.assertNotIn("excluded_by_ctx", why.get("remote", ""))
            self.assertNotIn("remote", {u["name"] for u in p["unavailable"]})

    def test_default_auto_circuit_marked_separately(self):
        with tempfile.TemporaryDirectory() as td:
            self._seed(td)
            reg = _registry()
            ctx = ac.build_ctx({}, td, "r-auto")
            out = ac.prepare_routing(ctx, "你好", td, reg, {})
            self.assertIn("remote", out.get("auto_circuit") or [])
            self.assertIn("remote", ctx.get("exclude_backends") or [])
            p = bd.plan("你好", ctx, reg)
            why = {u["name"]: u["why"] for u in p["unavailable"]}
            self.assertIn("auto_circuit", why.get("remote", ""),
                          "自动熔断不能误标为 excluded_by_ctx")
            self.assertNotIn("remote", p["chain"])

    def test_ignore_circuit_false_string_does_not_bypass(self):
        with tempfile.TemporaryDirectory() as td:
            self._seed(td)
            reg = _registry()
            ctx = ac.build_ctx({"ignore_circuit": "false"}, td, "r-false")
            out = ac.prepare_routing(ctx, "你好", td, reg, {})
            self.assertIn("remote", out.get("auto_circuit") or [])


class TestHealthReport(unittest.TestCase):
    def setUp(self):
        bd.reset_negative_cache()
        self._old_cfg = bd._SA_CFG_FILE
        self._old_cache = bd._DISP_CACHE
        bd._SA_CFG_FILE = None
        bd._DISP_CACHE = None
        bd.reset_sa_config_cache()

    def tearDown(self):
        bd._SA_CFG_FILE = self._old_cfg
        bd._DISP_CACHE = self._old_cache
        bd.reset_sa_config_cache()
        bd.reset_negative_cache()

    def test_report_health_circuit_cache_and_readonly(self):
        with tempfile.TemporaryDirectory() as td:
            st = ar.ActionStats(td)
            for _ in range(10):
                st.record("backend", "remote", False, 500)
                st.record("backend_class", "remote|chat", True, 100)
            # 写一条仍 active 的熔断台账（chat|remote）
            now = time.time()
            cp = _write_circuit(td, {
                "chat|remote": {"state": "open", "next_probe_at": now + 60,
                                "opened_at": now - 10}})
            bd._neg_fail(td, "remote", "chat", 30, task="t")
            rep = bd.sa_health_report(td, task_cls="chat")
            self.assertTrue(rep["ok"])
            self.assertEqual(rep["schema"], "dgtf.sa.backend_health.v1")
            self.assertEqual(rep["task_class"], "chat")
            rm = rep["backends"]["remote"]
            self.assertTrue(rm["class_scoped"])
            self.assertEqual(rm["health"]["ok_rate"], 1.0)
            self.assertEqual(rm["aggregate_health"]["ok_rate"], 0.0)
            self.assertTrue(rm["circuit_blocked"])
            rm_class = rep["backends"]["remote"]["health"]
            self.assertEqual(rm_class["n"], 10)
            self.assertIn("remote", rep["blocked"])
            self.assertIn("chat|remote", rep["circuit"]["backends"])
            self.assertEqual(rep["negative_cache"]["active"], 1)
            self.assertEqual(rep["negative_cache"]["entries"][0]["backend"],
                             "remote")
            self.assertFalse(rep["dispatch_cache"]["initialized"],
                             "GET 诊断不得懒建 dispatch 缓存")
            self.assertEqual(rep["dispatch_cache"]["ttl_configured_s"], 60.0)
            before = cp.read_text(encoding="utf-8")
            bd.sa_health_report(td, task_cls="chat")
            self.assertEqual(cp.read_text(encoding="utf-8"), before,
                             "健康诊断只读，不得写熔断/统计文件")

    def test_dispatch_cache_snapshot_initialized(self):
        bd.reset_dispatch_cache(ttl_s=7)
        snap = bd.dispatch_cache_snapshot()
        self.assertTrue(snap["initialized"])
        self.assertEqual(snap["cache"]["ttl_s"], 7.0)
        self.assertTrue(snap["explicit_ttl"])

    def test_report_tool_class_falls_back_aggregate(self):
        with tempfile.TemporaryDirectory() as td:
            st = ar.ActionStats(td)
            for _ in range(5):
                st.record("backend", "local_llm", True, 100)
                st.record("backend_class", "local_llm|chat", False, 900)
            rep = bd.sa_health_report(td, task_cls="tool")
            lm = rep["backends"]["local_llm"]
            self.assertFalse(lm["class_scoped"])
            self.assertEqual(lm["health"]["ok_rate"], 1.0)
            rep2 = bd.sa_health_report(td, task_cls="chat")
            self.assertTrue(rep2["backends"]["local_llm"]["class_scoped"])
            self.assertEqual(rep2["backends"]["local_llm"]["health"]["ok_rate"],
                             0.0)


class TestVersion(unittest.TestCase):
    def test_semver_ge(self):
        from dgtf_engine.sa.version import SEMVER, VERSION
        self.assertGreaterEqual(
            tuple(int(x) for x in SEMVER.split(".")), (0, 16, 21))
        self.assertRegex(VERSION, r"^V\d+\.\d+\.\d+$")


if __name__ == "__main__":
    unittest.main()
