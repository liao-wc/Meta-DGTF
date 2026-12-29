# -*- coding: utf-8 -*-
"""SA V0.16.0 判据：意图路由 + 熔断只读过滤 + local_first 本地加权。

覆盖：
  A：detect_intents 纯函数（chat / web_fresh / code_read / write /
     research / status / desktop / 显式覆盖 / 代码题不误判联网）；
  B：plan 意图路由（实时→网页、状态→mission、研究→engine、代码读→engine、
     local_first→local_llm、上下文题不路由网页）；
  C：熔断只读过滤（未过期跳过、过期放行、分类不串）；
  D：版本 0.16.0。
"""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from dgtf_engine.sa import backend_dispatch as bd
from dgtf_engine.sa import backend_router as br


class _B:
    def __init__(self, name, kind, cost, quality, available=True):
        self.name = name
        self.kind = kind
        self.cost = cost
        self.quality = quality
        self._av = available

    def available(self, ctx):
        return (True, "") if self._av else (False, "stub_down")

    def run(self, task, ctx=None, emit=None):
        return bd.BackendResult(True, answer="ok", note="stub")


def _registry():
    r = bd.BackendRegistry()
    for name, kind, cost, quality in (
            ("local_llm", bd.KIND_CHAT, bd.COST_LOCAL, 4),
            ("remote", bd.KIND_HYBRID, bd.COST_PAID, 5),
            ("dsh", bd.KIND_HYBRID, bd.COST_EXTERNAL, 4),
            ("engine", bd.KIND_TOOLS, bd.COST_LOCAL, 3),
            ("mission", bd.KIND_HYBRID, bd.COST_LOCAL, 2),
            ("workbuddy_chat", bd.KIND_CHAT, bd.COST_EXTERNAL, 4),
            ("workbuddy_tools", bd.KIND_HYBRID, bd.COST_EXTERNAL, 4),
            ("deepseek_web", bd.KIND_CHAT, bd.COST_FREE, 1),
            ("workbuddy_web", bd.KIND_CHAT, bd.COST_FREE, 0),
            ("actions", bd.KIND_TOOLS, bd.COST_FREE, 0),
            ("planned_actions", bd.KIND_HYBRID, bd.COST_FREE, 0),
            ("dry", bd.KIND_HYBRID, bd.COST_FREE, 0)):
        # 与真实 available 语义一致：动作/规划/dry 默认关
        avail = name not in ("actions", "planned_actions", "dry")
        r.register(_B(name, kind, cost, quality, available=avail))
    return r


class TestDetectIntents(unittest.TestCase):
    def test_basic_intents(self):
        self.assertEqual(br.detect_intents("你好")["intents"], ["chat"])
        self.assertIn("web_fresh", br.detect_intents("今天北京天气怎么样")["intents"])
        self.assertIn("web_fresh", br.detect_intents("查一下最新的黄金价格")["intents"])
        self.assertIn("code_read", br.detect_intents("读取 README 第一行")["intents"])
        self.assertIn("write_action", br.detect_intents("修改 tmp/a.txt 并运行测试")["intents"])
        self.assertIn("research", br.detect_intents("用引擎研究量子纠缠")["intents"])
        self.assertIn("status", br.detect_intents("系统巡检状态")["intents"])
        self.assertIn("desktop_agent", br.detect_intents("用浏览器打开网页并截图")["intents"])

    def test_code_or_context_not_web(self):
        self.assertNotIn("web_fresh",
                         br.detect_intents("搜索代码里的 local_llm_backend 函数")["intents"])
        self.assertNotIn("web_fresh",
                         br.detect_intents("我叫什么名字？")["intents"])
        self.assertNotIn("web_fresh",
                         br.detect_intents("查看最新版本的代码文件")["intents"])

    def test_explicit_override(self):
        d = br.detect_intents("随便", {"intents": ["web_fresh", "chat"]})
        self.assertTrue(d["explicit"])
        self.assertEqual(d["primary"], "web_fresh")


class TestIntentRouting(unittest.TestCase):
    def setUp(self):
        self.r = _registry()

    def test_web_fresh_routes_to_web_backends(self):
        p = bd.plan("今天北京天气怎么样", {"budget_mode": "balanced"}, self.r)
        self.assertIn("web_fresh", p["intents"])
        self.assertEqual(p["chosen"], "deepseek_web")
        self.assertEqual(p["chain"][:2], ["deepseek_web", "workbuddy_web"])
        p2 = bd.plan("今天北京天气怎么样",
                     {"allow_web_fresh": False, "budget_mode": "balanced"},
                     self.r)
        self.assertEqual(p2["chosen"], "remote")

    def test_context_question_keeps_web_out(self):
        p = bd.plan("我叫什么名字？", {"budget_mode": "balanced"}, self.r)
        self.assertNotIn("web_fresh", p["intents"])
        self.assertNotIn(p["chosen"], ("deepseek_web", "workbuddy_web"))

    def test_status_routes_to_mission(self):
        p = bd.plan("系统巡检状态", {"budget_mode": "balanced"}, self.r)
        self.assertEqual(p["intents"][0], "status")
        self.assertEqual(p["chosen"], "mission")
        self.assertEqual(p["chain"][0], "mission")

    def test_research_routes_to_engine(self):
        p = bd.plan("用引擎研究量子纠缠", {}, self.r)
        self.assertEqual(p["chosen"], "engine")

    def test_code_read_routes_to_engine(self):
        p = bd.plan("读取 README 第一行", {}, self.r)
        self.assertIn("code_read", p["intents"])
        self.assertEqual(p["chosen"], "engine")

    def test_local_first_now_includes_local_llm(self):
        p = bd.plan("你好", {"budget_mode": "local_first"}, self.r)
        self.assertEqual(p["chosen"], "local_llm")
        p2 = bd.plan("你好", {"budget_mode": "local_first",
                              "prefer_backend": "local_llm"}, self.r)
        self.assertEqual(p2["chosen"], "local_llm")


class TestCircuitFilter(unittest.TestCase):
    def _write(self, root, books):
        p = Path(root) / "dgtf_memory" / "sa_feedback"
        p.mkdir(parents=True, exist_ok=True)
        (p / "backend_circuit.json").write_text(
            json.dumps({"schema": "dgtf.sa.backend_circuit.v1",
                        "backends": books}, ensure_ascii=False),
            encoding="utf-8")

    def test_open_blocked_expired_allowed(self):
        with tempfile.TemporaryDirectory() as td:
            self._write(td, {"chat|local_llm": {
                "state": "open", "opened_at": 1, "next_probe_at": 9e12}})
            self.assertEqual(
                br.circuit_blocked_names(td, "chat"), {"local_llm"})
            self.assertEqual(br.circuit_blocked_names(td, "tool"), set())
            self._write(td, {"chat|local_llm": {
                "state": "open", "opened_at": 1, "next_probe_at": 1}})
            self.assertEqual(br.circuit_blocked_names(td, "chat"), set())

    def test_plan_skips_circuit_open_backend(self):
        with tempfile.TemporaryDirectory() as td:
            self._write(td, {"chat|local_llm": {
                "state": "open", "opened_at": 1, "next_probe_at": 9e12}})
            p = bd.plan("你好", {"root": td, "exclude_backends": ["remote"]},
                        _registry())
            self.assertNotIn("local_llm", p["chain"])
            why = {u["name"]: u["why"] for u in p["unavailable"]}
            self.assertIn("熔断", why.get("local_llm", ""))
            p2 = bd.plan("你好", {"root": td, "ignore_circuit": True,
                                  "exclude_backends": ["remote"]},
                         _registry())
            self.assertIn("local_llm", p2["chain"])


class TestVersion(unittest.TestCase):
    def test_semver(self):
        from dgtf_engine.sa.version import SEMVER, VERSION
        self.assertGreaterEqual(tuple(int(x) for x in SEMVER.split(".")), (0, 16, 0))
        self.assertRegex(VERSION, r"^V\d+\.\d+\.\d+$")


if __name__ == "__main__":
    unittest.main()
