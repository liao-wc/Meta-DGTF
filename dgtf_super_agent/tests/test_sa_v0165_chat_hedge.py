# -*- coding: utf-8 -*-
"""SA V0.16.5 判据：L4 只读 chat 延迟对冲。

覆盖：
  A：hedge_after_ms 开启且主后端慢 ⇒ partner 并发先回胜出，attempts 留痕；
  B：主后端在阈值内返回 ⇒ 不启动 partner；默认关闭时不并发；
  C：写/工具任务即使开 hedge 也不并发；两路都失败可继续降级到链上第三个后端；
  D：版本 0.16.5。
"""
from __future__ import annotations

import time
import unittest

from dgtf_engine.sa import backend_dispatch as bd


class _Stub:
    def __init__(self, name, delay=0.0, ok=True, answer="ok"):
        self.name = name
        self.kind = bd.KIND_CHAT
        self.cost = bd.COST_LOCAL
        self.quality = 4
        self.delay = delay
        self.ok = ok
        self.answer = answer
        self.calls = 0

    def available(self, ctx):
        return True, ""

    def run(self, task, ctx=None, emit=None):
        self.calls += 1
        if self.delay:
            time.sleep(self.delay)
        if not self.ok:
            raise RuntimeError("boom")
        return bd.BackendResult(True, answer=self.answer, note="stub")


def _planned(chain):
    return {"chain": list(chain), "reasons": [], "unavailable": []}


class TestHedge(unittest.TestCase):
    def setUp(self):
        bd.reset_negative_cache()

    def tearDown(self):
        bd.reset_negative_cache()

    def _reg(self, *bs):
        r = bd.BackendRegistry()
        for b in bs:
            r.register(b)
        return r

    def test_slow_primary_hedged_by_fast_partner(self):
        p1 = _Stub("local_llm", delay=0.3, answer="slow")
        p2 = _Stub("workbuddy_chat", delay=0.01, answer="fast")
        t0 = time.time()
        out = bd.dispatch("你好", {"hedge_after_ms": 40}, self._reg(p1, p2),
                          planned=_planned(["local_llm", "workbuddy_chat"]))
        dt = time.time() - t0
        self.assertTrue(out["ok"])
        self.assertEqual(out["backend"], "workbuddy_chat")
        self.assertEqual(out["answer"], "fast")
        self.assertLess(dt, 0.25)
        self.assertEqual((p1.calls, p2.calls), (1, 1))
        self.assertTrue((out["meta"] or {}).get("hedged"))
        self.assertEqual((out["meta"] or {}).get("hedged_from"), "local_llm")
        notes = {a["backend"]: a for a in out["attempts"]}
        self.assertEqual(notes["local_llm"]["note"], "hedged_out")

    def test_fast_primary_no_partner_and_default_off(self):
        p1 = _Stub("local_llm", delay=0.01, answer="fast")
        p2 = _Stub("workbuddy_chat", delay=0.01, answer="partner")
        out = bd.dispatch("你好", {"hedge_after_ms": 200}, self._reg(p1, p2),
                          planned=_planned(["local_llm", "workbuddy_chat"]))
        self.assertEqual(out["backend"], "local_llm")
        self.assertEqual(p2.calls, 0)
        self.assertEqual(len(out["attempts"]), 1)

        p1b = _Stub("local_llm", delay=0.05, answer="slow")
        p2b = _Stub("workbuddy_chat", delay=0.01, answer="partner")
        out2 = bd.dispatch("你好", {}, self._reg(p1b, p2b),
                           planned=_planned(["local_llm", "workbuddy_chat"]))
        self.assertEqual(out2["backend"], "local_llm")
        self.assertEqual(p2b.calls, 0)

    def test_write_task_never_hedged(self):
        p1 = _Stub("local_llm", delay=0.05, answer="slow")
        p2 = _Stub("workbuddy_chat", delay=0.01, answer="partner")
        out = bd.dispatch("修改 tmp/a.txt 并运行测试",
                          {"hedge_after_ms": 10},
                          self._reg(p1, p2),
                          planned=_planned(["local_llm", "workbuddy_chat"]))
        self.assertTrue(out["ok"])
        self.assertEqual(out["backend"], "local_llm")
        self.assertEqual(p2.calls, 0)

    def test_both_fail_falls_through_to_third(self):
        p1 = _Stub("local_llm", delay=0.01, ok=False)
        p2 = _Stub("workbuddy_chat", delay=0.01, ok=False)
        p3 = _Stub("deepseek_web", delay=0.01, answer="third")
        out = bd.dispatch(
            "你好", {"hedge_after_ms": 30}, self._reg(p1, p2, p3),
            planned=_planned(["local_llm", "workbuddy_chat", "deepseek_web"]))
        self.assertTrue(out["ok"])
        self.assertEqual(out["backend"], "deepseek_web")
        self.assertEqual(out["answer"], "third")
        self.assertEqual(p3.calls, 1)
        names = [a["backend"] for a in out["attempts"]]
        self.assertEqual(names, ["local_llm", "workbuddy_chat", "deepseek_web"])


class TestVersion(unittest.TestCase):
    def test_semver(self):
        from dgtf_engine.sa.version import SEMVER, VERSION
        self.assertGreaterEqual(tuple(int(x) for x in SEMVER.split(".")), (0, 16, 5))
        self.assertRegex(VERSION, r"^V\d+\.\d+\.\d+$")


if __name__ == "__main__":
    unittest.main()
