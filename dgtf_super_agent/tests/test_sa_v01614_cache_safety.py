# -*- coding: utf-8 -*-
"""SA V0.16.14 判据：L5/L4 缓存与入口守卫（指纹完整 + 视觉硬约束 + 开关/负 TTL 语义）。

覆盖：
  A：缓存指纹纳入会改变答案的 ctx 字段（thinking / memory / llm_model /
     session_id / reply_style / use_web_tools / reasoning_effort / system_extra），
     任一变化必须 miss；run_id/record_stats/hedge_after_ms 等控制键不碎片化命中；
  B：环境模型变化（DGTF_SA_LOCAL_LLM_MODEL）改变指纹；
  C：dispatch_cache / ignore_dispatch_cache 接受 bool/0/"false"/"true" 字符串；
  D：allow_web_fresh / allow_status_route / record_stats 等字符串/0 开关统一生效；
  E：显式 ctx.backend 不能绕过带图 vision 硬约束；支持 vision 的显式后端可用；
  F：negative_ttl_s=0 在 ctx/env/配置下统一表示关闭负缓存（重复失败会重试）；
  G：版本 ≥ 0.16.14。
"""
from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from dgtf_engine.sa import backend_dispatch as bd


class _B:
    def __init__(self, name, kind=bd.KIND_CHAT, cost=bd.COST_LOCAL,
                 quality=4, capabilities=(), ok=True, answer="ok"):
        self.name = name
        self.kind = kind
        self.cost = cost
        self.quality = quality
        self.capabilities = tuple(capabilities)
        self.ok = ok
        self.answer = answer
        self.calls = 0

    def available(self, ctx):
        return True, ""

    def run(self, task, ctx=None, emit=None):
        self.calls += 1
        return bd.BackendResult(self.ok, answer=self.answer if self.ok else "",
                                note="stub" if self.ok else "boom")


def _planned(*chain):
    return {"chain": list(chain), "reasons": [], "unavailable": []}


def _rows(root):
    p = Path(root) / "dgtf_memory" / "sa_feedback" / "action_stats.json"
    if not p.is_file():
        return {}
    return json.loads(p.read_text(encoding="utf-8")).get("rows") or {}


def _router_registry():
    r = bd.BackendRegistry()
    for name, kind, cost, quality, caps in (
            ("local_llm", bd.KIND_CHAT, bd.COST_LOCAL, 4, ("chat",)),
            ("remote", bd.KIND_HYBRID, bd.COST_PAID, 5, ("chat", "vision")),
            ("dsh", bd.KIND_HYBRID, bd.COST_EXTERNAL, 4, ("chat", "tools")),
            ("engine", bd.KIND_TOOLS, bd.COST_LOCAL, 3, ("tools",)),
            ("mission", bd.KIND_HYBRID, bd.COST_LOCAL, 2, ("chat",)),
            ("workbuddy_chat", bd.KIND_CHAT, bd.COST_EXTERNAL, 4, ("chat",)),
            ("deepseek_web", bd.KIND_CHAT, bd.COST_FREE, 1, ("chat",)),
            ("workbuddy_web", bd.KIND_CHAT, bd.COST_FREE, 0, ("chat",)),
            ("dry", bd.KIND_HYBRID, bd.COST_FREE, 0, ("chat",))):
        r.register(_B(name, kind, cost, quality, caps))
    return r


class TestCacheFingerprint(unittest.TestCase):
    def setUp(self):
        bd.reset_negative_cache()
        bd.reset_dispatch_cache(ttl_s=60)

    def tearDown(self):
        bd.reset_dispatch_cache(ttl_s=0)
        bd.reset_negative_cache()

    def test_answer_affecting_ctx_changes_miss(self):
        with tempfile.TemporaryDirectory() as td:
            s = _B("local_llm", answer="A")
            reg = bd.BackendRegistry()
            reg.register(s)
            base = {"root": td, "dispatch_cache": True}
            o1 = bd.dispatch("你好", base, reg)
            self.assertEqual(o1["stop_reason"], "ok")
            self.assertEqual(s.calls, 1)
            # 同指纹命中
            self.assertEqual(bd.dispatch("你好", base, reg)["stop_reason"],
                             "cache_hit")
            self.assertEqual(s.calls, 1)

            variants = [
                {"llm_model": "model-B"},
                {"llm_base_url": "http://127.0.0.1:9999/v1"},
                {"thinking": "enabled"},
                {"reasoning_effort": "high"},
                {"memory": "SECRET-USER-B"},
                {"reply_style": "warm"},
                {"use_web_tools": False},
                {"session_id": "session-B"},
                {"system_extra": "system-B"},
            ]
            for extra in variants:
                before = s.calls
                o = bd.dispatch("你好", dict(base, **extra), reg)
                self.assertEqual(s.calls, before + 1,
                                 "改变答案字段应 miss: %r" % (extra,))
                self.assertNotEqual(o["stop_reason"], "cache_hit", extra)

            # 控制/记账键不参与指纹：同 base 仍命中旧条目
            for extra in ({"run_id": "r-2"}, {"record_stats": False},
                          {"record_feedback": False},
                          {"hedge_after_ms": 999}, {"negative_ttl_s": 0},
                          {"route_trace_id": "trace-2"}):
                o = bd.dispatch("你好", dict(base, **extra), reg)
                self.assertEqual(o["stop_reason"], "cache_hit",
                                 "控制键不应碎片化缓存: %r" % (extra,))

    def test_env_model_change_changes_fingerprint(self):
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("DGTF_SA_LOCAL_LLM_MODEL", None)
            fp1 = bd._cache_fingerprint({"dispatch_cache": True})
            os.environ["DGTF_SA_LOCAL_LLM_MODEL"] = "qwen-test-B"
            fp2 = bd._cache_fingerprint({"dispatch_cache": True})
        self.assertTrue(fp1)
        self.assertTrue(fp2)
        self.assertNotEqual(fp1, fp2)


class TestSwitchSemantics(unittest.TestCase):
    def setUp(self):
        self._old_cfg = bd._SA_CFG_FILE
        bd._SA_CFG_FILE = None
        bd.reset_sa_config_cache()
        bd.reset_negative_cache()

    def tearDown(self):
        bd._SA_CFG_FILE = self._old_cfg
        bd.reset_sa_config_cache()
        bd.reset_negative_cache()

    def test_dispatch_cache_switch_strings(self):
        env = {k: v for k, v in os.environ.items()
               if k != "DGTF_SA_DISPATCH_CACHE"}
        with mock.patch.dict(os.environ, env, clear=True), \
                mock.patch.object(bd, "sa_config",
                                  return_value={"dispatch_cache": True}):
            self.assertTrue(bd._dispatch_cache_eligible("你好", {}))
            for off in (False, 0, "0", "false", "off", "no", ""):
                self.assertFalse(
                    bd._dispatch_cache_eligible("你好",
                                                {"dispatch_cache": off}),
                    "dispatch_cache=%r 应关闭" % (off,))
            for on in (True, 1, "1", "true", "on", "yes"):
                self.assertTrue(
                    bd._dispatch_cache_eligible("你好",
                                                {"dispatch_cache": on}),
                    "dispatch_cache=%r 应开启" % (on,))
            for off in (False, 0, "0", "false"):
                self.assertTrue(bd._dispatch_cache_eligible(
                    "你好", {"ignore_dispatch_cache": off}))
            for on in (True, 1, "1", "true"):
                self.assertFalse(bd._dispatch_cache_eligible(
                    "你好", {"ignore_dispatch_cache": on}))

    def test_allow_route_switches_accept_strings_and_zero(self):
        reg = _router_registry()
        for off in (False, 0, "0", "false", "off"):
            p = bd.plan("帮我查一下今天的天气",
                        {"allow_web_fresh": off,
                         "budget_mode": "balanced"}, reg)
            self.assertNotIn(p["chosen"],
                             ("deepseek_web", "workbuddy_web"), off)
            p2 = bd.plan("系统巡检状态",
                         {"allow_status_route": off}, reg)
            self.assertNotEqual(p2["chosen"], "mission", off)
        p3 = bd.plan("帮我查一下今天的天气",
                     {"allow_web_fresh": "true",
                      "budget_mode": "balanced"}, reg)
        self.assertEqual(p3["chosen"], "deepseek_web")
        p4 = bd.plan("系统巡检状态", {"allow_status_route": "true"}, reg)
        self.assertEqual(p4["chosen"], "mission")

    def test_record_stats_switch_strings(self):
        with tempfile.TemporaryDirectory() as td:
            reg = bd.BackendRegistry()
            reg.register(_B("local_llm"))
            out = bd.dispatch("你好", {"root": td, "record_stats": "false"},
                              reg, planned=_planned("local_llm"))
            self.assertTrue(out["ok"])
            self.assertEqual(_rows(td), {})
            out2 = bd.dispatch("你好", {"root": td, "record_stats": "true"},
                               reg, planned=_planned("local_llm"))
            self.assertTrue(out2["ok"])
            self.assertEqual(_rows(td)["backend|local_llm"]["n"], 1)

    def test_flag_helpers(self):
        for off in (False, 0, "0", "false", "off", "no", ""):
            self.assertTrue(bd._flag_off(off), off)
            self.assertFalse(bd._flag_on(off), off)
        for on in (True, 1, "1", "true", "on", "yes"):
            self.assertFalse(bd._flag_off(on), on)
            self.assertTrue(bd._flag_on(on), on)
        self.assertFalse(bd._flag_off(None))
        self.assertTrue(bd._flag_on(None, True))
        self.assertFalse(bd._flag_on(None))


class TestVisionExplicitGuard(unittest.TestCase):
    def test_explicit_non_vision_backend_rejected_for_images(self):
        reg = _router_registry()
        p = bd.plan("请看这张图，说明里面是什么",
                    {"backend": "local_llm",
                     "images": [{"path": "x.png"}]}, reg)
        self.assertEqual(p["chain"], [])
        self.assertEqual(p["chosen"], "")
        self.assertTrue(any("视觉" in str(x) for x in p["reasons"]),
                        p["reasons"])

    def test_explicit_vision_backend_allowed_for_images(self):
        reg = _router_registry()
        p = bd.plan("请看这张图", {"backend": "remote",
                                  "images": [{"path": "x.png"}]}, reg)
        self.assertEqual(p["chain"], ["remote"])
        self.assertEqual(p["chosen"], "remote")

    def test_auto_vision_chain_still_works(self):
        reg = _router_registry()
        p = bd.plan("请看这张图", {"images": [{"path": "x.png"}]}, reg)
        self.assertEqual(p["chain"], ["remote"])


class TestNegativeTtlZero(unittest.TestCase):
    def setUp(self):
        self._old_cfg = bd._SA_CFG_FILE
        bd._SA_CFG_FILE = None
        bd.reset_sa_config_cache()
        bd.reset_negative_cache()

    def tearDown(self):
        bd._SA_CFG_FILE = self._old_cfg
        bd.reset_sa_config_cache()
        bd.reset_negative_cache()

    def _run_two(self, ctx=None, env=None):
        p1 = _B("local_llm", ok=False)
        p2 = _B("workbuddy_chat", ok=True)
        reg = bd.BackendRegistry()
        reg.register(p1)
        reg.register(p2)
        c = dict(ctx or {})
        old = os.environ.get("DGTF_SA_NEGATIVE_TTL")
        try:
            if env is None:
                os.environ.pop("DGTF_SA_NEGATIVE_TTL", None)
            else:
                os.environ.update(env)
            bd.dispatch("你好", c, reg,
                        planned=_planned("local_llm", "workbuddy_chat"))
            out2 = bd.dispatch("你好", c, reg,
                               planned=_planned("local_llm",
                                                "workbuddy_chat"))
        finally:
            if old is None:
                os.environ.pop("DGTF_SA_NEGATIVE_TTL", None)
            else:
                os.environ["DGTF_SA_NEGATIVE_TTL"] = old
        return p1.calls, out2

    def test_ctx_zero_retries_failed_backend(self):
        calls, out = self._run_two({"negative_ttl_s": 0})
        self.assertEqual(calls, 2, "ctx 0 应关闭负缓存并重试")
        self.assertNotEqual(out["attempts"][0]["note"],
                            "negative_cache_open")

    def test_env_zero_retries_failed_backend(self):
        calls, out = self._run_two({}, {"DGTF_SA_NEGATIVE_TTL": "0"})
        self.assertEqual(calls, 2, "env 0 应关闭负缓存并重试")
        self.assertNotEqual(out["attempts"][0]["note"],
                            "negative_cache_open")

    def test_config_zero_retries_failed_backend(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "cfg.yaml"
            p.write_text("sa:\n  negative_ttl_s: 0\n", encoding="utf-8")
            bd._SA_CFG_FILE = str(p)
            bd.reset_sa_config_cache()
            calls, out = self._run_two({})
            self.assertEqual(calls, 2, "配置 0 应关闭负缓存并重试")
            self.assertNotEqual(out["attempts"][0]["note"],
                                "negative_cache_open")


class TestVersion(unittest.TestCase):
    def test_semver_ge(self):
        from dgtf_engine.sa.version import SEMVER, VERSION
        self.assertGreaterEqual(
            tuple(int(x) for x in SEMVER.split(".")), (0, 16, 14))
        self.assertRegex(VERSION, r"^V\d+\.\d+\.\d+$")


if __name__ == "__main__":
    unittest.main()
