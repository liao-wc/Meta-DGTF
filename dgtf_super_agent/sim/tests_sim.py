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


if __name__ == "__main__":
    reset_sa_caches()
    unittest.main()
