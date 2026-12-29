# -*- coding: utf-8 -*-
"""SA V0.16.12 判据：L1 意图路由从“识别”走到“生效”（自然问法 + 负例）。

覆盖：
  A：个人上下文只认自指/回指，“帮我查/帮我查询”不再被裸“我”误杀；
  B：自然联网问法（帮我查天气 / 查金价 / 搜索新闻）plan 链首走免费网页，
     即使带“搜索”工具词；allow_web_fresh=False 可回退；
  C：research 意图真正把 engine 提前（“深度研究…”不再落 remote）；
  D：desktop_agent 操作意图把 dsh 提前（“用浏览器打开网页并截图”）；
     浏览器原理/怎么操作类解释问法不得误触发 DSH，可显式关闭；
  E：代码/README 检索不被误判成 web_fresh；
  F：oracle decision.plan 携带 task_class/intents，arch planned 链与
     dispatch 的熔断/负缓存类别一致；
  G：版本 ≥ 0.16.12。
"""
from __future__ import annotations

import tempfile
import unittest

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
        avail = name not in ("actions", "planned_actions", "dry")
        r.register(_B(name, kind, cost, quality, available=avail))
    return r


class TestNaturalWebRouting(unittest.TestCase):
    def setUp(self):
        self.r = _registry()

    def test_bawo_cha_not_misread_as_personal_context(self):
        self.assertFalse(br.is_context_question("帮我查一下今天的天气"))
        self.assertFalse(br.is_context_question("帮我查询最新的黄金价格"))
        self.assertEqual(
            br.detect_intents("帮我查一下今天的天气")["intents"][0], "web_fresh")
        self.assertEqual(
            br.detect_intents("帮我查询最新的黄金价格")["intents"][0],
            "web_fresh")

    def test_natural_web_queries_choose_web(self):
        for q in ("帮我查一下今天的天气", "帮我查询最新的黄金价格",
                  "搜索一下最新的 AI 新闻", "今天北京天气怎么样"):
            p = bd.plan(q, {}, self.r)
            self.assertEqual(p["chosen"], "deepseek_web", (q, p["chain"]))
            self.assertEqual(p["chain"][:2],
                             ["deepseek_web", "workbuddy_web"], (q, p["chain"]))

    def test_search_news_overrides_generic_tool_word(self):
        self.assertIn("web_fresh",
                      br.detect_intents("搜索一下最新的 AI 新闻")["intents"])
        p = bd.plan("搜索一下最新的 AI 新闻", {}, self.r)
        self.assertEqual(p["chosen"], "deepseek_web")
        p2 = bd.plan("搜索一下最新的 AI 新闻",
                     {"allow_web_fresh": False}, self.r)
        self.assertNotIn(p2["chosen"], ("deepseek_web", "workbuddy_web"))
        self.assertIn("engine", p2["chain"][:3])

    def test_web_explicitly_disabled_still_falls_back(self):
        p = bd.plan("帮我查一下今天的天气",
                    {"allow_web_fresh": False,
                     "budget_mode": "balanced"}, self.r)
        self.assertEqual(p["chosen"], "remote")
        self.assertNotIn("deepseek_web", p["chain"][:1])

    def test_code_search_stays_local_not_web(self):
        for q in ("搜索代码里的 local_llm_backend 函数",
                  "搜索 README 里的部署说明"):
            self.assertNotIn("web_fresh", br.detect_intents(q)["intents"], q)
            p = bd.plan(q, {}, self.r)
            self.assertNotIn(p["chosen"], ("deepseek_web", "workbuddy_web"), q)

    def test_write_intent_never_routed_web(self):
        p = bd.plan("修改最新版本的配置文件并运行测试", {}, self.r)
        self.assertNotIn("deepseek_web", p["chain"][:2])
        self.assertNotIn("workbuddy_web", p["chain"][:2])


class TestContextPatterns(unittest.TestCase):
    def setUp(self):
        self.r = _registry()

    def test_self_and_back_reference_detected(self):
        for q in ("我叫什么名字？", "我的名字是什么", "我是谁",
                  "你还记得我吗", "刚才我问了什么", "之前说过什么",
                  "你叫什么名字", "对话历史里提到过什么"):
            self.assertTrue(br.is_context_question(q), q)
        for q in ("你好", "帮我查一下今天的天气", "给我讲个笑话",
                  "今天北京天气怎么样", "深度研究一下量子纠缠"):
            self.assertFalse(br.is_context_question(q), q)

    def test_context_question_excludes_web_backends(self):
        for q in ("我叫什么名字？", "我的名字是什么", "刚才我问了什么"):
            p = bd.plan(q, {}, self.r)
            self.assertNotIn(p["chosen"], ("deepseek_web", "workbuddy_web"), q)
            self.assertNotIn("web_fresh", p["intents"], q)


class TestResearchAndDesktopRouting(unittest.TestCase):
    def setUp(self):
        self.r = _registry()

    def test_research_intent_routes_engine(self):
        self.assertEqual(
            br.detect_intents("深度研究一下量子纠缠")["intents"][0], "research")
        p = bd.plan("深度研究一下量子纠缠", {}, self.r)
        self.assertEqual(p["chosen"], "engine")
        self.assertEqual(p["chain"][0], "engine")
        p2 = bd.plan("深度研究一下量子纠缠",
                     {"allow_research_route": False}, self.r)
        self.assertNotEqual(p2["chosen"], "engine")

    def test_desktop_action_routes_dsh(self):
        q = "用浏览器打开网页并截图"
        self.assertIn("desktop_agent", br.detect_intents(q)["intents"])
        p = bd.plan(q, {}, self.r)
        self.assertEqual(p["chosen"], "dsh")
        self.assertEqual(p["chain"][0], "dsh")
        for mode in ("balanced", "local_first", "frugal", "premium"):
            p2 = bd.plan(q, {"budget_mode": mode}, self.r)
            self.assertEqual(p2["chosen"], "dsh", mode)
        p3 = bd.plan(q, {"allow_desktop_route": False}, self.r)
        self.assertNotEqual(p3["chosen"], "dsh")

    def test_browser_explanation_not_forced_to_dsh(self):
        for q in ("浏览器缓存是什么", "用浏览器怎么截图", "浏览器和 DS 的区别"):
            p = bd.plan(q, {}, self.r)
            self.assertNotEqual(p["chosen"], "dsh", (q, p["chain"]))


class TestOraclePlanCarriesClass(unittest.TestCase):
    def test_decision_plan_has_task_class_and_intents(self):
        from dgtf_engine.sa.arch import oracle
        r = _registry()
        with tempfile.TemporaryDirectory() as td:
            rec = oracle.decide({"task": "你好", "ctx": {}, "root": td,
                                 "permission": "workspace-write"}, r)
        plan = rec.get("plan") or {}
        self.assertEqual(plan.get("task_class"), "chat")
        self.assertIn("chat", plan.get("intents") or [])
        self.assertTrue(plan.get("chain"))


class TestVersion(unittest.TestCase):
    def test_semver_ge(self):
        from dgtf_engine.sa.version import SEMVER, VERSION
        self.assertGreaterEqual(
            tuple(int(x) for x in SEMVER.split(".")), (0, 16, 12))
        self.assertRegex(VERSION, r"^V\d+\.\d+\.\d+$")


if __name__ == "__main__":
    unittest.main()
