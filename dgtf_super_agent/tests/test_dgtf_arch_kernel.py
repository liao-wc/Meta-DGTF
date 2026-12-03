# -*- coding: utf-8 -*-
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from dgtf_engine.sa import backend_dispatch as bd
from dgtf_super_agent.src.dgtf_arch import (audit, external, kernel, oracle,
                                             output)


class EngineStub(bd.BackendPort):
    name = "engine"
    kind = bd.KIND_TOOLS
    cost = bd.COST_LOCAL
    quality = 3

    def available(self, ctx):
        return True, ""

    def run(self, task, ctx, emit=None):
        return bd.BackendResult(True, answer="引擎答案", note="engine:stub")


class TestKernelPort(unittest.TestCase):
    def test_kernel_status(self):
        st = kernel.status()
        self.assertTrue(st["ok"], st)
        self.assertGreaterEqual(st["modules"], 130)
        self.assertTrue(st["engine_exists"])

    def test_oracle_uses_kernel_route(self):
        r = bd.BackendRegistry()
        r.register(EngineStub())
        rec = oracle.decide({"task": "完整研究这个机制", "ctx": {"engine": "dgtf_engine"},
                             "run_id": "sa-k1", "root": ".", "permission": "workspace-write"}, r)
        self.assertEqual(rec["engine"], "dgtf_engine")
        self.assertTrue(rec.get("kernel_route"), rec)
        self.assertTrue(rec["kernel_route"].get("route"))

    def test_kernel_engine_adapter(self):
        from unittest import mock
        from dgtf_super_agent.src.dgtf_arch import engine as engine_mod
        plan = {"request": {"task": "研究问题", "root": "."},
                "route": ["0", "1", "both", "all"],
                "dispatch_plan": {"chain": ["engine"], "chosen": "engine"},
                "budget": {"max_wall_s": 30}}
        fake = {"ok": True, "answer": "内核答案",
                "lanes": {"0": {"lane": "0", "status": "done", "output": "探索"}},
                "pack_path": "outputs/x.packed.json", "engine": "ported",
                "rc": 0, "ms": 12}
        with mock.patch.object(kernel, "run_engine", return_value=fake):
            res = engine_mod.KernelEngine(bd.BackendRegistry()).run(plan, {})
        self.assertTrue(res["ok"])
        self.assertEqual(res["name"], "kernel_engine")
        self.assertEqual(res["answer"], "内核答案")
        self.assertIn("kernel_pack", res["meta"])

    def test_output_and_audit_use_kernel_pack(self):
        pack = kernel.pack("任务", "答案", evidence=[{"url": "https://e.com"}])
        eng = {"name": "agent_loop", "ok": True, "answer": "答案",
               "backend": "remote", "stop_reason": "ok",
               "lanes": {"1": {"lane": "1", "status": "done", "output": "答案"}},
               "evidence": [{"url": "https://e.com"}], "tools": 1,
               "meta": {"kernel_pack": pack}}
        out = output.schedule(eng)
        self.assertTrue(out.get("kernel"))
        self.assertEqual(out["kernel"].get("schema"), "dgtf.output_dispatch.v1")
        rep = audit.pre_output(out, eng, {"decision": {}, "request": {"ctx": {}}})
        self.assertTrue(any(c["id"].startswith("kernel.") for c in rep["checks"]))
        arch = {"answer": "答案", "task": "任务",
                "output": out, "engine": eng}
        det = external.deterministic(arch)
        self.assertTrue(det.get("kernel"))


if __name__ == "__main__":
    unittest.main()