# -*- coding: utf-8 -*-
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from dgtf_engine.sa import backend_dispatch as bd
from dgtf_super_agent.src import dgtf_arch
from dgtf_super_agent.src.dgtf_arch import oracle, review


class FakeBackend(bd.BackendPort):
    kind = bd.KIND_CHAT
    name = "remote"

    def __init__(self, answer):
        self._answer = answer

    def available(self, ctx):
        return True, ""

    def run(self, task, ctx, emit=None):
        return bd.BackendResult(True, answer=self._answer)


class FakeClient:
    def complete(self, system, user, json_mode=False):
        if "复核器" in system:
            if "修复后的完整答案" in user:
                return '{"negative": false, "reason": "ok"}'
            return '{"negative": true, "reason": "答案不完整"}'
        return "修复后的完整答案"


class TestFullPower(unittest.TestCase):
    def test_deep_task_uses_native_auto(self):
        r = bd.BackendRegistry()
        r.register(FakeBackend("x"))
        d = oracle.decide({"task": "请做深度研究并给完整报告",
                           "ctx": {}, "root": ".",
                           "permission": "workspace-write"}, r)
        self.assertEqual(d["engine"], "dgtf_native")
        self.assertEqual(d["need"], "deep")

    def test_native_takeover_runs_through_arch(self):
        from dgtf_super_agent.src.dgtf_native.executor import ReferenceExecutor
        root = Path(tempfile.mkdtemp())
        try:
            out = dgtf_arch.run(
                "请做深度研究并给出完整报告：DGTF 三平面架构分别是什么？",
                ctx={"run_id": "sa-native-takeover", "native_policy": "takeover",
                     "permission": "read-only",
                     "native_executor": ReferenceExecutor(),
                     "native_cache": False},
                registry=_reg("fallback"), root=root)
            arch = out["arch"]
            self.assertEqual((arch.get("engine") or {}).get("name"),
                             "dgtf_native")
            self.assertTrue((arch.get("native") or {}).get("frames"))
            self.assertTrue(out["answer"])
            self.assertTrue((arch.get("review") or {}).get("native_aware"))
        finally:
            shutil.rmtree(root, ignore_errors=True)

    def test_chat_does_not_call_full_review(self):
        root = Path(tempfile.mkdtemp())
        try:
            with mock.patch.object(review, "full_power_review_and_repair",
                                   side_effect=AssertionError("chat must not call LLM review")):
                out = dgtf_arch.run("你好", ctx={"run_id": "sa-fp-chat"},
                                    registry=_reg("正常回答"),
                                    root=root)
            self.assertEqual(out["answer"], "正常回答")
        finally:
            shutil.rmtree(root, ignore_errors=True)

    def test_task_uses_llm_review_and_repair(self):
        root = Path(tempfile.mkdtemp())
        try:
            with mock.patch.object(review, "_review_client", return_value=FakeClient()):
                out = dgtf_arch.run("分析一下这份资料", ctx={
                    "run_id": "sa-fp-repair", "permission": "read-only",
                    "layer_retrieval": "off", "native_policy": "off"},
                    registry=_reg("坏答案"), root=root)
            arch = out["arch"]
            self.assertEqual(out["answer"], "修复后的完整答案")
            self.assertTrue((arch.get("review") or {}).get("full_power"))
            self.assertEqual((arch.get("review") or {}).get("review_repairs"), 1)
            self.assertNotEqual(arch["audit"]["status"], "fail")
            self.assertTrue((arch.get("publication") or {}).get("published"))
        finally:
            shutil.rmtree(root, ignore_errors=True)


def _reg(answer):
    r = bd.BackendRegistry()
    r.register(FakeBackend(answer))
    return r


if __name__ == "__main__":
    unittest.main()