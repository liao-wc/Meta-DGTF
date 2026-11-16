# -*- coding: utf-8 -*-
"""统一后端调度层判据：能力匹配 / 成本排序 / 显式指定 / 降级 / 留痕。

全部用假后端，零 IO、零 API 成本。
"""
from __future__ import annotations

import unittest

from dgtf_super_agent.src import backend_dispatch as bd


class Stub(bd.BackendPort):
    def __init__(self, name, kind=bd.KIND_CHAT, cost=bd.COST_FREE,
                 ok=True, answer="", available=True, why=""):
        self.name = name
        self.kind = kind
        self.cost = cost
        self.ok = ok
        self.answer = answer or name
        self._available = available
        self._why = why
        self.calls = []

    def available(self, ctx):
        return self._available, self._why

    def run(self, task, ctx, emit=None):
        self.calls.append(task)
        return bd.BackendResult(ok=self.ok, answer=self.answer,
                                note="stub " + self.name)


def reg(*items):
    r = bd.BackendRegistry()
    for b in items:
        r.register(b)
    return r


class TestBackendDispatch(unittest.TestCase):
    def test_registry_basics(self):
        r = reg(Stub("b"))
        self.assertEqual(r.names(), ["b"])
        self.assertIs(r.get("b").name, "b")
        with self.assertRaises(ValueError):
            r.register(Stub("", kind="wat"))

    def test_plan_cost_order_within_same_capability(self):
        r = reg(Stub("paid_chat", cost=bd.COST_PAID),
                Stub("free_chat", cost=bd.COST_FREE),
                Stub("local_chat", cost=bd.COST_LOCAL))
        p = bd.plan("你好", {}, r)
        self.assertEqual(p["chain"], ["free_chat", "local_chat", "paid_chat"])
        self.assertEqual(p["chosen"], "free_chat")
        self.assertTrue(any("零成本" not in x for x in p["reasons"]))

    def test_plan_tools_priority(self):
        r = reg(Stub("chat", kind=bd.KIND_CHAT, cost=bd.COST_FREE),
                Stub("tools", kind=bd.KIND_TOOLS, cost=bd.COST_EXTERNAL))
        p = bd.plan("帮我写文件并运行测试", {}, r)
        self.assertEqual(p["chosen"], "tools", "工具任务应优先能动手的后端")
        self.assertEqual(p["chain"], ["tools", "chat"], "对话后端只能当降级候选")
        p2 = bd.plan("今天天气怎么样", {}, r)
        self.assertEqual(p2["chosen"], "chat")

    def test_needs_tools_explicit_override(self):
        self.assertTrue(bd.needs_tools("随便聊聊", {"needs_tools": True}))
        self.assertFalse(bd.needs_tools("帮我写文件", {"needs_tools": False}))

    def test_plan_skips_unavailable_and_records_reason(self):
        r = reg(Stub("free_chat", available=False, why="登录态失效"),
                Stub("local_chat", cost=bd.COST_LOCAL))
        p = bd.plan("你好", {}, r)
        self.assertEqual(p["chain"], ["local_chat"])
        self.assertEqual(p["unavailable"],
                         [{"name": "free_chat", "why": "登录态失效"}])

    def test_plan_explicit_backend_is_exclusive(self):
        a, b = Stub("a", cost=bd.COST_PAID), Stub("b", cost=bd.COST_FREE)
        r = reg(a, b)
        p = bd.plan("你好", {"backend": "a"}, r)
        self.assertEqual(p["chain"], ["a"], "显式指定不能偷偷降级到更便宜的")
        self.assertIn("显式指定", " ".join(p["reasons"]))

    def test_plan_explicit_missing_or_unavailable(self):
        r = reg(Stub("a"))
        self.assertEqual(bd.plan("x", {"backend": "nope"}, r)["chain"], [])
        r2 = reg(Stub("a", available=False, why="没登录"))
        p = bd.plan("x", {"backend": "a"}, r2)
        self.assertEqual(p["chain"], [])
        self.assertIn("没登录", " ".join(p["reasons"]))

    def test_dispatch_stops_on_first_success(self):
        a, b = Stub("a", ok=False), Stub("b", ok=True, answer="B 答的")
        r = reg(a, b)
        out = bd.dispatch("你好", {}, r)
        self.assertTrue(out["ok"])
        self.assertEqual(out["backend"], "b")
        self.assertEqual(out["answer"], "B 答的")
        self.assertEqual(len(out["attempts"]), 2)
        self.assertEqual(a.calls, ["你好"])
        self.assertEqual(b.calls, ["你好"])

    def test_dispatch_falls_back_and_logs_everything(self):
        a, b, c = Stub("a", ok=False), Stub("b", ok=False), Stub("c", ok=True)
        events = []
        out = bd.dispatch("任务", {}, reg(a, b, c), emit=events.append)
        self.assertTrue(out["ok"])
        self.assertEqual(out["backend"], "c")
        self.assertEqual([x["backend"] for x in out["attempts"]], ["a", "b", "c"])
        types = [e.get("type") for e in events]
        self.assertEqual(types.count("dispatch_plan"), 1)
        self.assertEqual(types.count("dispatch_attempt"), 3)
        self.assertTrue(all(isinstance(x.get("ms"), int) for x in out["attempts"]))

    def test_dispatch_all_failed(self):
        r = reg(Stub("a", ok=False), Stub("b", ok=False))
        out = bd.dispatch("任务", {}, r)
        self.assertFalse(out["ok"])
        self.assertEqual(out["stop_reason"], "all_failed")
        self.assertEqual(out["answer"], "")

    def test_dispatch_no_backend(self):
        out = bd.dispatch("任务", {}, reg())
        self.assertFalse(out["ok"])
        self.assertEqual(out["stop_reason"], "no_backend")
        self.assertEqual(out["attempts"], [])

    def test_dispatch_catches_backend_exception(self):
        class Boom(bd.BackendPort):
            name = "boom"
            kind = bd.KIND_CHAT
            cost = bd.COST_FREE

            def run(self, task, ctx, emit=None):
                raise RuntimeError("网页选择器失效")

        r = reg(Boom(), Stub("ok", ok=True))
        out = bd.dispatch("任务", {}, r)
        self.assertTrue(out["ok"])
        self.assertIn("网页选择器失效", out["attempts"][0]["note"])

    def test_dry_run_never_mixes_into_real_chain(self):
        """演练后端一旦混进真实链，就会用"演练：…"制造**假成功**。"""
        from dgtf_super_agent.src.backend_impls import DryBackend
        r = reg(DryBackend(), Stub("real", ok=True))
        self.assertEqual(bd.plan("你好", {}, r)["chain"], ["real"],
                         "演练后端默认不可用")
        p = bd.plan("你好", {"dry_run": True}, r)
        self.assertEqual(p["chain"], ["dry"], "演练模式必须只跑 dry")
        out = bd.dispatch("你好", {"dry_run": True}, r)
        self.assertTrue(out["ok"])
        self.assertEqual(out["backend"], "dry")

    def test_timeline_normalizes_events(self):
        events = [
            {"type": "dispatch_plan", "chain": ["actions", "dsh"],
             "reasons": ["任务类型：工具/任务"]},
            {"type": "dispatch_attempt", "backend": "actions", "ok": False,
             "note": "动作被拒"},
            {"type": "dispatch_attempt", "backend": "dsh", "ok": True,
             "note": "done"},
            {"type": "action", "op": "mkdir", "ok": True, "note": "mkdir tmp/x"},
            {"type": "unknown_event", "note": "原样保留"},
        ]
        rows = bd.timeline(events)
        self.assertEqual(len(rows), 5)
        self.assertEqual(rows[0]["type"], "dispatch_plan")
        self.assertIn("actions → dsh", rows[0]["text"])
        self.assertIn("✗", rows[1]["text"])
        self.assertFalse(rows[1]["ok"])
        self.assertTrue(rows[2]["ok"])
        self.assertIn("mkdir", rows[3]["text"])
        self.assertIn("原样保留", rows[4]["text"])

    def test_state_ctx_forces_actions_and_step(self):
        from dgtf_super_agent.src import executor_port as ep
        ctx = ep._state_to_ctx({
            "goal": "", "actions": [{"op": "mkdir", "path": "tmp/x"}],
            "step": 2, "root": "/tmp"}, 90)
        self.assertEqual(ctx["backend"], "actions",
                         "显式动作必须照单执行，不能被调度层当对话任务")
        self.assertEqual(ctx["step"], 2, "driver 每步一条的语义不能丢")

    def test_backend_result_dict_is_bounded(self):
        x = bd.BackendResult(True, "a" * 20000, output="b" * 20000)
        d = x.as_dict()
        self.assertLessEqual(len(d["answer"]), 8000)
        self.assertLessEqual(len(d["output"]), 4000)


if __name__ == "__main__":
    unittest.main()
