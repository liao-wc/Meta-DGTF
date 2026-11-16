"""仿真台自身的判据（并入 SA 测试套件）。

跑法：
    python -m unittest dgtf_super_agent.sim.tests_sim -v
覆盖四件事：确定性、场景隔离、判据有牙、端口可还原。
"""
from __future__ import annotations

import unittest

from .dsh import FakeDSH
from .llm import LLMFactory
from .clock import VirtualClock
from .ports import bind, reset_sa_caches
from .scenario import (ANSWER_SCRIPTS, build_answer_matrix, build_routing_matrix,
                       run_case)


class TestSimHarness(unittest.TestCase):
    def test_determinism_same_digests(self):
        cases = build_routing_matrix((1, 2))[:24] + build_answer_matrix((1,))
        first = [run_case(c)["trace"].digest() for c in cases]
        second = [run_case(c)["trace"].digest() for c in cases]
        self.assertEqual(first, second, "同 seed 两次跑出的决策轨迹不一致")

    def test_cache_isolated_between_cases(self):
        import dgtf_super_agent.src.route_kernel as rk
        cases = build_answer_matrix((1,))
        for c in cases:
            run_case(c)
            self.assertEqual(len(rk._ANSWER_CACHE), 0, "场景结束后答案缓存没清空")
            self.assertEqual(len(rk._FP_CACHE), 0, "场景结束后指纹缓存没清空")

    def test_mutation_has_teeth(self):
        import dgtf_super_agent.src.route_kernel as rk
        cases = build_routing_matrix((1,))[:24]
        orig = rk._needs_fallback
        killed = 0
        try:
            rk._needs_fallback = lambda snap: False
            for c in cases:
                if not run_case(c)["ok"]:
                    killed += 1
        finally:
            rk._needs_fallback = orig
        self.assertGreater(killed, 0, "变异体没被杀死 ⇒ 断言没有牙")

    def test_bad_llm_not_returned_as_answer(self):
        cases = [c for c in build_answer_matrix((1,)) if c.fault == "malformed_then_ok"]
        self.assertTrue(cases, "矩阵里没有 malformed 用例")
        for c in cases:
            r = run_case(c)
            self.assertTrue(r["ok"], "坏 JSON 用例应通过（不得把 JSON 当答案）: " + str(r["detail"]))

    def test_dsh_down_does_not_block_answer(self):
        cases = [c for c in build_answer_matrix((1,))
                 if c.fault == "ok" and c.dsh_state == "down"]
        for c in cases:
            r = run_case(c)
            self.assertTrue(r["ok"], "问答路径不该依赖 DSH: " + str(r["detail"]))

    def test_ports_restored_after_bind(self):
        import dgtf_super_agent.src.dsh_client as dsh_mod
        import dgtf_super_agent.src.llm as llm_mod
        orig_avail = dsh_mod.available
        orig_llm = llm_mod.OpenAICompatibleClient
        with bind(LLMFactory(ANSWER_SCRIPTS["ok"]), FakeDSH("up"), VirtualClock()):
            self.assertIsNot(dsh_mod.available, orig_avail, "绑定没生效")
        self.assertIs(dsh_mod.available, orig_avail, "退出后 DSH 端口没还原")
        self.assertIs(llm_mod.OpenAICompatibleClient, orig_llm, "退出后 LLM 端口没还原")


class TestAutonomyLoop(unittest.TestCase):
    def test_loop_matrix_all_green(self):
        from .scenarios_autonomy import build_loop_matrix, run_loop_case
        bad = [c.cid for c in build_loop_matrix() if not run_loop_case(c)["ok"]]
        self.assertEqual(bad, [], "自主循环矩阵有红：%s" % bad)

    def _driver(self):
        from dgtf_super_agent.src import autonomy_driver as drv
        import tempfile
        from pathlib import Path
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name)
        return drv, base

    def test_tick_reaches_budget(self):
        from unittest import mock
        from dgtf_super_agent.src import autonomy_driver as drv
        from dgtf_super_agent.src import autonomy_loop as loop
        drv_tmp, base = self._driver()
        st = loop.new_state("tick 测试", max_steps=2)
        st["status"] = loop.STATUS_RUNNING
        with mock.patch.object(drv, "STATE_PATH", base / "latest.json"), \
                mock.patch.object(drv, "EVENTS_PATH", base / "events.jsonl"):
            drv.save_state(st)
            drv._tick_once(drv.step_fake, lambda: True, now=1.0)
            drv._tick_once(drv.step_fake, lambda: True, now=2.0)
            out = drv.load_state()
        self.assertEqual(out["status"], loop.STATUS_DONE)
        self.assertEqual(out["stop_reason"], "budget_steps")
        self.assertEqual(out["step"], 2)
        self.assertEqual(len(out["history"]), 2)

    def test_tick_waits_when_env_down(self):
        from unittest import mock
        from dgtf_super_agent.src import autonomy_driver as drv
        from dgtf_super_agent.src import autonomy_loop as loop
        drv_tmp, base = self._driver()
        st = loop.new_state("env 测试", max_steps=2)
        st["status"] = loop.STATUS_RUNNING
        with mock.patch.object(drv, "STATE_PATH", base / "latest.json"), \
                mock.patch.object(drv, "EVENTS_PATH", base / "events.jsonl"):
            drv.save_state(st)
            drv._tick_once(drv.step_fake, lambda: False, now=1.0)
            out = drv.load_state()
        self.assertEqual(out["status"], loop.STATUS_WAITING)
        self.assertEqual(out["step"], 0, "环境不可用时不该消耗步数")

    def test_stop_keeps_terminal_state(self):
        from unittest import mock
        from dgtf_super_agent.src import autonomy_driver as drv
        from dgtf_super_agent.src import autonomy_loop as loop
        drv_tmp, base = self._driver()
        st = loop.new_state("stop 测试", max_steps=1)
        st["status"] = loop.STATUS_DONE
        st["stop_reason"] = "budget_steps"
        with mock.patch.object(drv, "STATE_PATH", base / "latest.json"), \
                mock.patch.object(drv, "EVENTS_PATH", base / "events.jsonl"):
            drv.save_state(st)
            r = drv.stop()
            out = drv.load_state()
        self.assertEqual(out["status"], loop.STATUS_DONE, "stop 不得把已完成改写成 blocked")
        self.assertEqual(out["stop_reason"], "budget_steps")
        self.assertEqual(r.get("note"), "already_terminal")


if __name__ == "__main__":
    reset_sa_caches()
    unittest.main()
