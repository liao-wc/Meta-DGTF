# -*- coding: utf-8 -*-
"""SA V0.16.16 判据：App 两条 unified 入口共用 SA ctx 白名单与路由预热。

覆盖：
  A：build_ctx 透传 sa.* / allow_* / autonomy / native / prefer_backend 等，
     未知键与 task/source 不进入 ctx，不改原 payload，默认值正确；
  B：prepare_routing 生产路径补 task_class / route_trace_id / 统计偏好 / 熔断排除；
     dry_run 只补 task_class，不写 trace/统计/熔断；
  C：已有 prefer_backend 不被统计覆盖；ActionStats 足够样本时自动选优；
  D：App 默认直调块与 _super_agent_unified_run_impl 都调用共用构建器/预热器
     （静态契约，防两条入口再次漂移）；
  E：版本 ≥ 0.16.16。
"""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from dgtf_engine.sa import app_context as ac
from dgtf_engine.sa import backend_dispatch as bd


class _RegB:
    def __init__(self, name, kind, cost, quality, caps):
        self.name = name
        self.kind = kind
        self.cost = cost
        self.quality = quality
        self.capabilities = tuple(caps)

    def available(self, ctx):
        return True, ""

    def run(self, task, ctx=None, emit=None):
        return bd.BackendResult(True, answer="ok")


def _registry(*names):
    r = bd.BackendRegistry()
    specs = {"local_llm": (bd.KIND_CHAT, bd.COST_LOCAL, 4),
             "remote": (bd.KIND_HYBRID, bd.COST_PAID, 5),
             "workbuddy_chat": (bd.KIND_CHAT, bd.COST_EXTERNAL, 4),
             "engine": (bd.KIND_TOOLS, bd.COST_LOCAL, 3)}
    for n in names or ("local_llm", "remote", "workbuddy_chat", "engine"):
        kind, cost, q = specs[n]
        caps = ("chat",) if kind == bd.KIND_CHAT else ("chat", "tools")
        r.register(_RegB(n, kind, cost, q, caps))
    return r


def _rows(root):
    p = Path(root) / "dgtf_memory" / "sa_feedback" / "action_stats.json"
    if not p.is_file():
        return {}
    return json.loads(p.read_text(encoding="utf-8")).get("rows") or {}


class TestBuildCtx(unittest.TestCase):
    def test_whitelist_and_defaults(self):
        payload = {
            "task": "你好", "mode": "v2", "backend": "local_llm",
            "engine": "backend_chain", "prefer_backend": "local_llm",
            "autonomy": "full", "autonomy_mode": "full", "permission": "full",
            "native_tools": True, "native_backend_policy": "on",
            "optional_backends": False, "orchestration": "shadow",
            "orchestration_max_nodes": 5, "feedback_rl_explore": True,
            "feedback_rl_c": 0.6, "profile": "full",
            "hedge_after_ms": 80, "dispatch_cache": True,
            "dispatch_cache_ttl_s": 45, "negative_ttl_s": 0,
            "record_stats": "false", "record_feedback": False,
            "ignore_negative_cache": True, "ignore_dispatch_cache": "true",
            "ignore_circuit": 1, "allow_web_fresh": "false",
            "allow_status_route": "0", "allow_research_route": False,
            "allow_desktop_route": 0, "allow_local_llm": "off",
            "allow_planning": False, "allow_relay": "false",
            "intents": ["chat"],
            # 未在白名单/不应外泄
            "source": "webhook", "actor": "bot", "source_context": {"k": "v"},
            "some_secret": "SECRET", "token": "SECRET",
        }
        before = json.dumps(payload, ensure_ascii=False, sort_keys=True)
        ctx = ac.build_ctx(payload, "/tmp/root", "sa-123")
        self.assertEqual(json.dumps(payload, ensure_ascii=False, sort_keys=True),
                         before, "build_ctx 不得改原 payload")
        self.assertEqual(ctx["root"], "/tmp/root")
        self.assertEqual(ctx["mode"], "v2")
        self.assertEqual(ctx["run_id"], "sa-123")
        for k in ("backend", "engine", "prefer_backend", "autonomy",
                  "autonomy_mode", "permission", "native_tools",
                  "native_backend_policy", "optional_backends",
                  "orchestration", "orchestration_max_nodes",
                  "feedback_rl_explore", "feedback_rl_c", "profile",
                  "hedge_after_ms", "dispatch_cache", "dispatch_cache_ttl_s",
                  "negative_ttl_s", "record_stats", "record_feedback",
                  "ignore_negative_cache", "ignore_dispatch_cache",
                  "ignore_circuit", "allow_web_fresh", "allow_status_route",
                  "allow_research_route", "allow_desktop_route",
                  "allow_local_llm", "allow_planning", "allow_relay",
                  "intents"):
            self.assertIn(k, ctx, k)
        for k in ("task", "source", "actor", "source_context",
                  "some_secret", "token"):
            self.assertNotIn(k, ctx, k)

    def test_defaults_and_no_prefer(self):
        ctx = ac.build_ctx({"task": "hi"}, "r")
        self.assertEqual(ctx, {"root": "r", "mode": "auto"})
        ctx2 = ac.build_ctx({"prefer_backend": "dsh"}, "r", "id1")
        self.assertEqual(ctx2["prefer_backend"], "dsh")


class TestPrepareRouting(unittest.TestCase):
    def setUp(self):
        bd.reset_negative_cache()

    def tearDown(self):
        bd.reset_negative_cache()

    def test_production_sets_class_and_trace(self):
        with tempfile.TemporaryDirectory() as td:
            reg = _registry()
            ctx = ac.build_ctx({"task": "你好"}, td, "sa-r1")
            out = ac.prepare_routing(ctx, "你好", td, reg, {"task": "你好"})
            self.assertEqual(out["task_class"], "chat")
            self.assertEqual(ctx["task_class"], "chat")
            self.assertTrue(out["route_trace_id"].startswith("route-"))
            self.assertEqual(ctx["route_trace_id"], out["route_trace_id"])
            self.assertNotEqual(out.get("skipped"), "dry_run")
            self.assertIn("route|backend", _rows(td))

    def test_dry_run_skips_side_effects(self):
        with tempfile.TemporaryDirectory() as td:
            reg = _registry()
            ctx = ac.build_ctx({"dry_run": True}, td, "sa-r2")
            out = ac.prepare_routing(ctx, "你好", td, reg, {"dry_run": True})
            self.assertEqual(out["task_class"], "chat")
            self.assertEqual(out["skipped"], "dry_run")
            self.assertEqual(out["route_trace_id"], "")
            self.assertEqual(_rows(td), {})
            self.assertNotIn("route_trace_id", ctx)

    def test_existing_prefer_not_overridden(self):
        with tempfile.TemporaryDirectory() as td:
            reg = _registry()
            # 让 route_preference 有数据也不得覆盖显式 prefer
            st = Path(td) / "dgtf_memory" / "sa_feedback"
            st.mkdir(parents=True)
            from dgtf_engine.sa.arch.action_runtime import ActionStats
            for _ in range(5):
                ActionStats(td).record("backend", "workbuddy_chat", True, 10)
                ActionStats(td).record("backend", "local_llm", True, 10)
            ctx = ac.build_ctx({"prefer_backend": "local_llm"}, td, "sa-r3")
            out = ac.prepare_routing(ctx, "你好", td, reg, {})
            self.assertEqual(ctx["prefer_backend"], "local_llm")
            self.assertEqual(out["preferred"], "")

    def test_failing_backend_excluded_and_trace_recorded(self):
        with tempfile.TemporaryDirectory() as td:
            reg = _registry()
            from dgtf_engine.sa.arch.action_runtime import ActionStats
            for _ in range(5):
                ActionStats(td).record("backend_class",
                                       "workbuddy_chat|chat", False, 500)
            ctx = ac.build_ctx({}, td, "sa-r4")
            out = ac.prepare_routing(ctx, "你好", td, reg, {})
            self.assertIn("workbuddy_chat", out["excluded"])
            self.assertIn("workbuddy_chat", ctx["exclude_backends"])
            self.assertTrue(out["route_trace_id"])

    def test_stats_preference_selected_when_present(self):
        with tempfile.TemporaryDirectory() as td:
            reg = _registry()
            from dgtf_engine.sa.arch.action_runtime import ActionStats
            for n in ("local_llm", "remote", "workbuddy_chat", "engine"):
                for _ in range(4):
                    ActionStats(td).record("backend", n,
                                           n == "workbuddy_chat", 50.0)
            ctx = ac.build_ctx({}, td, "sa-r5")
            out = ac.prepare_routing(ctx, "你好", td, reg, {})
            self.assertEqual(out["preferred"], "workbuddy_chat")
            self.assertEqual(ctx["prefer_backend"], "workbuddy_chat")


class TestServerSourceContract(unittest.TestCase):
    def test_both_unified_paths_use_shared_builders(self):
        src = (Path(__file__).resolve().parents[2]
               / "dgtf_app" / "server.py").read_text(encoding="utf-8")
        self.assertGreaterEqual(src.count("_sa_build_ctx("), 2,
                                "两条 unified 入口都应调用 build_ctx")
        self.assertGreaterEqual(src.count("_sa_prep_route("), 2,
                                "两条 unified 入口都应调用 prepare_routing")
        self.assertIn("from dgtf_engine.sa.app_context import", src)


class TestVersion(unittest.TestCase):
    def test_semver_ge(self):
        from dgtf_engine.sa.version import SEMVER, VERSION
        self.assertGreaterEqual(
            tuple(int(x) for x in SEMVER.split(".")), (0, 16, 16))
        self.assertRegex(VERSION, r"^V\d+\.\d+\.\d+$")


if __name__ == "__main__":
    unittest.main()
