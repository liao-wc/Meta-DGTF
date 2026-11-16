import unittest
from unittest import mock

from dgtf_super_agent.src import route_kernel as rk


# 内核新增了 AnswerPolicy / AdvancedPolicy / ProductionPolicy 前置分支。
# 本文件这两条判据测的是 **state 路线的子路由与回退机制本身**，
# 必须关掉前置执行器选择，否则调用在到达 StatePolicy 之前就被 AnswerPolicy
# 截走（policy=answer，route_path=['answer','local']）—— 那是判据打桩点失效，
# 不是被测能力回归。关的是"入口"，不是放宽断言。
STATE_ROUTE_ONLY = dict(
    answer_llm=False,
    advanced_auto=False,
    autonomy_enabled=False,
    production_engine=False,
    all_on_profile=False,
)


class TestRouteKernel(unittest.TestCase):
    def test_needs_fallback(self):
        self.assertTrue(rk._needs_fallback({}))
        self.assertTrue(rk._needs_fallback({"status": "blocked", "answer": "x"}))
        self.assertTrue(rk._needs_fallback({"status": "done", "answer": ""}))
        self.assertFalse(rk._needs_fallback({
            "status": "done", "answer": "ok",
            "review": {"negative": False}}))

    def test_fixed_is_state_driven_subroute(self):
        def fake_state(self):
            return {"status": "done", "answer": "state answer",
                    "review": {"negative": False}, "skipped": []}

        def fake_fixed(self):
            return {"status": "done", "answer": "fixed answer",
                    "policy": "fixed", "route_name": "fixed",
                    "route_path": ["fixed"]}

        events = []
        with mock.patch.object(rk.StatePolicy, "run", fake_state), \
                mock.patch.object(rk.FixedPolicy, "run", fake_fixed):
            snap = rk.run_route_kernel("固定四层", root=".", out_dir=".",
                                       mode="state", emit=events.append,
                                       fallback=False, **STATE_ROUTE_ONLY)
        self.assertEqual(snap["answer"], "fixed answer")
        self.assertEqual(snap["subroute"], "fixed")
        self.assertEqual(snap["subroute_reason"], "explicit_fixed_route")
        self.assertEqual(snap["route_path"], ["state", "fixed"])
        self.assertTrue(any(e.get("type") == "subroute" for e in events))

    def test_state_falls_back_to_fixed(self):
        def fake_state(self):
            self.emit({"type": "phase", "phase": "0", "status": "done"})
            return {"status": "blocked", "answer": "",
                    "review": {"negative": True}}

        def fake_fixed(self):
            return {"status": "done", "answer": "fixed answer",
                    "policy": "fixed", "mode": "fixed", "review": {}}

        events = []
        with mock.patch.object(rk.StatePolicy, "run", fake_state), \
                mock.patch.object(rk.FixedPolicy, "run", fake_fixed):
            snap = rk.run_route_kernel("task", root=".", out_dir=".",
                                       mode="state", emit=events.append,
                                       fallback=True, **STATE_ROUTE_ONLY)
        self.assertEqual(snap["policy"], "fixed")
        self.assertEqual(snap["fallback_from"], "state")
        self.assertEqual(snap["primary_status"], "blocked")
        self.assertTrue(any(e.get("type") in ("subroute", "fallback")
                            for e in events))
        self.assertEqual(snap["route_path"], ["state", "fixed"])

    def test_answer_policy_preempts_state_when_enabled(self):
        """把"前置分支会截走 state"这个新行为显式登记，别只修旧判据。

        否则两条老判据被隔离后，就没人证明前置路由真的还在工作。
        """
        def fake_state(self):
            return {"status": "done", "answer": "state answer",
                    "review": {"negative": False}, "skipped": []}

        called = []

        def fake_answer(self):
            called.append(1)
            # 按真实 AnswerPolicy 的返回结构打桩，否则断言的是桩自己
            return {"status": "done", "answer": "answer answer",
                    "policy": "answer", "route_path": ["answer", "local"]}

        with mock.patch.object(rk.StatePolicy, "run", fake_state), \
                mock.patch.object(rk.AnswerPolicy, "run", fake_answer):
            snap = rk.run_route_kernel("随便一个问题", root=".", out_dir=".",
                                       mode="state", emit=lambda e: None,
                                       fallback=False, answer_llm=True)
        self.assertTrue(called, "answer_llm=True 时 AnswerPolicy 必须被调用")
        self.assertEqual(snap["answer"], "answer answer",
                         "AnswerPolicy 的结果必须成为最终快照")
        self.assertEqual(snap["policy"], "answer")
        self.assertNotIn(snap.get("subroute"), ("fixed",),
                         "前置问答分支不应再产生 state→fixed 子路由")


if __name__ == "__main__":
    unittest.main()
