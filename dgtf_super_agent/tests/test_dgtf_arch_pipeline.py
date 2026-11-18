# -*- coding: utf-8 -*-
import os
import tempfile
import unittest
from pathlib import Path

from dgtf_super_agent.src import backend_dispatch as bd
from dgtf_super_agent.src import dgtf_arch
from dgtf_super_agent.src.dgtf_arch import publication


class Stub(bd.BackendPort):
    def __init__(self, name="remote", ok=True, answer="测试答案", kind=bd.KIND_CHAT):
        self.name = name
        self.kind = kind
        self.cost = bd.COST_FREE
        self.quality = 5
        self._ok = ok
        self._answer = answer

    def available(self, ctx):
        return True, ""

    def run(self, task, ctx, emit=None):
        return bd.BackendResult(self._ok, answer=self._answer, note="stub")


def registry(**kw):
    r = bd.BackendRegistry()
    r.register(Stub(**kw))
    return r


class TestPipeline(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())

    def test_chat_runs_all_11_layers_and_publishes(self):
        out = dgtf_arch.run("你好", ctx={"run_id": "sa-p1", "session_id": "s"},
                            registry=registry(), root=self.root)
        self.assertTrue(out["ok"])
        self.assertEqual(out["answer"], "测试答案")
        arch = out["arch"]
        self.assertEqual(len(arch["layers"]), 11)
        self.assertEqual([x["layer"] for x in arch["layers"]],
                         [str(i) for i in range(11)])
        self.assertEqual(arch["audit"]["status"], "pass")
        self.assertTrue(arch["publication"]["published"])
        d = Path(arch["publication"]["final_dir"])
        for name in ("answer.md", "run.json", "audit.json",
                     "acceptance.json", "external.json", "trace.ndjson"):
            self.assertTrue((d / name).is_file(), name)
        self.assertEqual(arch["external"]["status"], "unverified")

    def test_backend_failure_blocks_publication(self):
        out = dgtf_arch.run("任务", ctx={"run_id": "sa-p2"},
                            registry=registry(ok=False, answer=""),
                            root=self.root)
        self.assertFalse(out["ok"])
        arch = out["arch"]
        self.assertEqual(arch["audit"]["status"], "fail")
        self.assertFalse(arch["publication"]["published"])
        rd = self.root / "dgtf_memory" / "super_agent_runs" / "sa-p2"
        self.assertTrue((rd / "_staging" / "BLOCKED.json").is_file())
        self.assertFalse((rd / "answer.md").is_file())

    def test_empty_answer_blocks(self):
        out = dgtf_arch.run("任务", ctx={"run_id": "sa-p3"},
                            registry=registry(answer=""), root=self.root)
        self.assertFalse(out["ok"])
        self.assertEqual(out["arch"]["audit"]["status"], "fail")
        self.assertFalse(out["arch"]["publication"]["published"])

    def test_dry_run_uses_dry_engine(self):
        r = bd.BackendRegistry()
        from dgtf_super_agent.src.backend_impls import DryBackend
        r.register(DryBackend())
        out = dgtf_arch.run("你好", ctx={"run_id": "sa-p4", "dry_run": True},
                            registry=r, root=self.root)
        self.assertTrue(out["ok"])
        self.assertEqual(out["arch"]["decision"]["engine"], "dry")
        self.assertIn("演练", out["answer"])

    def test_legacy_wrap_and_signoff(self):
        legacy = {"id": "sa-legacy", "task": "旧任务", "final": "旧答案",
                  "status": "done", "created": 1700000000.0,
                  "backend": "remote", "stop_reason": "ok",
                  "attempts": [], "plan": {}, "mode": "local",
                  "kind": "local", "session_id": "s"}
        arch = dgtf_arch.wrap_terminal_run(legacy, root=self.root)
        self.assertTrue(arch["legacy"])
        self.assertEqual(len(arch["layers"]), 11)
        self.assertTrue(arch["publication"]["published"])
        self.assertEqual(arch["answer"], "旧答案")
        res = dgtf_arch.signoff(self.root, "sa-legacy", "pass", note="ok")
        self.assertTrue(res["ok"])
        self.assertEqual(res["external"]["authority"], "human_signoff")
        self.assertEqual(res["external"]["status"], "pass")

    def test_engine_fallback_to_backend_chain(self):
        from unittest import mock
        from dgtf_super_agent.src.dgtf_arch import engine as engine_mod
        r = bd.BackendRegistry()
        r.register(Stub(name="remote", answer="remote"))
        r.register(Stub(name="mission", answer="mission"))
        plan = {"request": {"task": "工具任务", "root": str(self.root)},
                "route": ["1", "all"], "engine": "agent_loop",
                "dispatch_plan": {"chain": ["remote", "mission"],
                                  "chosen": "remote", "reasons": []},
                "budget": {"max_steps": 2, "max_tool_steps": 2,
                           "max_wall_s": 30, "max_tokens": 0},
                "decision": {"engine": "agent_loop"}}
        bad = engine_mod.engine_result("agent_loop", ok=False,
                                       stop_reason="exception",
                                       backend="remote",
                                       attempts=[{"backend": "remote", "ok": False}])
        with mock.patch.object(engine_mod, "_run_agent_loop",
                               return_value=bad):
            res = engine_mod.run_engine(plan, r, {"root": str(self.root)})
        self.assertTrue(res["ok"])
        self.assertEqual(res["backend"], "mission")
        self.assertEqual(res["fallback_from"], "agent_loop")

    def test_dispatch_compat_fields(self):
        out = dgtf_arch.run("你好", ctx={"run_id": "sa-p5"},
                            registry=registry(), root=self.root)
        for key in ("ok", "answer", "backend", "stop_reason", "plan",
                    "attempts", "arch"):
            self.assertIn(key, out)


if __name__ == "__main__":
    unittest.main()