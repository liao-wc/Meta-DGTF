# -*- coding: utf-8 -*-
import os
import tempfile
import unittest
from pathlib import Path

from dgtf_engine.sa import backend_dispatch as bd
from dgtf_super_agent.src.dgtf_arch import oracle
from dgtf_super_agent.src.dgtf_native import policy


class Stub(bd.BackendPort):
    name = "remote"
    kind = bd.KIND_HYBRID
    cost = bd.COST_FREE
    quality = 5
    capabilities = ("tools",)

    def available(self, ctx):
        return True, ""

    def run(self, task, ctx, emit=None):
        return bd.BackendResult(True, answer="x")


def reg():
    r = bd.BackendRegistry()
    r.register(Stub())
    return r


class TestNativePolicy(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix="native_policy_"))
        self.old = os.environ.get("DGTF_SA_NATIVE_STATE")
        os.environ["DGTF_SA_NATIVE_STATE"] = str(
            self.root / "dgtf_memory" / "native" / "policy_state.json")

    def tearDown(self):
        if self.old is None:
            os.environ.pop("DGTF_SA_NATIVE_STATE", None)
        else:
            os.environ["DGTF_SA_NATIVE_STATE"] = self.old

    def test_modes_and_eligibility(self):
        self.assertEqual(policy.mode({"native_policy": "shadow"}), "shadow")
        self.assertEqual(policy.mode({"native_policy": "takeover"}), "takeover")
        ok, why = policy.eligible(
            "请做深度研究并给出完整报告",
            {"task": "请做深度研究并给出完整报告", "permission": "read-only"},
            {"native_policy": "takeover"}, self.root)
        self.assertTrue(ok, why)
        self.assertIn(why, ("readonly_research",))
        ok2, _ = policy.eligible(
            "修改文件并运行测试",
            {"task": "修改文件并运行测试", "permission": "workspace-write"},
            {"native_policy": "takeover"}, self.root)
        self.assertFalse(ok2)

    def test_breaker_opens_and_resets(self):
        policy.record_result(False, self.root, error="boom")
        self.assertFalse(policy.breaker_open(self.root))
        policy.record_result(False, self.root, error="boom2")
        self.assertTrue(policy.breaker_open(self.root))
        ok, why = policy.eligible(
            "请做深度研究", {"task": "请做深度研究"},
            {"native_policy": "takeover"}, self.root)
        self.assertFalse(ok)
        self.assertEqual(why, "native_breaker_open")
        policy.record_result(True, self.root)
        self.assertFalse(policy.breaker_open(self.root))

    def test_oracle_guard_blocks_open_breaker(self):
        policy.record_result(False, self.root)
        policy.record_result(False, self.root)
        d = oracle.decide({
            "task": "请做深度研究并给出完整报告",
            "root": str(self.root), "permission": "read-only",
            "ctx": {"native_policy": "takeover"}}, reg())
        self.assertNotEqual(d["engine"], "dgtf_native")
        self.assertTrue(any("native_policy guard" in w for w in d["why"]))

    def test_oracle_takeover_when_closed(self):
        d = oracle.decide({
            "task": "请做深度研究并给出完整报告",
            "root": str(self.root), "permission": "read-only",
            "ctx": {"native_policy": "takeover"}}, reg())
        self.assertEqual(d["engine"], "dgtf_native")


if __name__ == "__main__":
    unittest.main()
