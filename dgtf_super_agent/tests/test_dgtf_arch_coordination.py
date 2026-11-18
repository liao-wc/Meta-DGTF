# -*- coding: utf-8 -*-
import tempfile
import time
import unittest
from pathlib import Path

from dgtf_super_agent.src import backend_dispatch as bd
from dgtf_super_agent.src import dgtf_arch
from dgtf_super_agent.src.dgtf_arch.coordination import (build_profile,
                                                         build_plan,
                                                         select_engine)
from dgtf_super_agent.src.dgtf_arch.coordination.coordinator import run_plan


class FakeBackend(bd.BackendPort):
    kind = bd.KIND_CHAT
    name = "remote"

    def available(self, ctx):
        return True, ""

    def run(self, task, ctx, emit=None):
        return bd.BackendResult(True, answer="固定答案")


def reg():
    r = bd.BackendRegistry()
    r.register(FakeBackend())
    return r


class TestCoordination(unittest.TestCase):
    def test_profiles(self):
        p = build_profile("你好")
        self.assertEqual(p["intent"], "chat")
        self.assertTrue(p["pure_chat"])
        p = build_profile("请做深度研究并给出证据")
        self.assertEqual(p["intent"], "decision")
        self.assertEqual(p["side_effect"], "none")
        p = build_profile("修改 README 并运行测试")
        self.assertEqual(p["side_effect"], "execute")
        self.assertGreaterEqual(p["complexity"], 3)

    def test_engine_ranking(self):
        self.assertEqual(select_engine(build_profile("你好"))["engine"],
                         "backend_chain")
        self.assertEqual(select_engine(build_profile("请做深度研究"))["engine"],
                         "dgtf_native")
        self.assertEqual(select_engine(build_profile("修改 README 并测试"))["engine"],
                         "agent_loop")
        explicit = select_engine(build_profile("你好"), {"engine": "dry"})
        self.assertTrue(explicit["explicit"])
        self.assertEqual(explicit["engine"], "dry")

    def test_planner_single_and_multi(self):
        one = build_plan({"task": "你好"}, reg(), ctx={"orchestration": "shadow"})
        self.assertEqual(len(one["nodes"]), 1)
        multi = build_plan({"task": "分析资料并写一份报告"},
                           reg(), ctx={"orchestration": "shadow"})
        self.assertGreaterEqual(len(multi["nodes"]), 2)
        self.assertEqual(multi["nodes"][1]["depends_on"], ["n1"])

    def test_coordinator_parallel_and_dependency(self):
        active = [0]
        peak = [0]
        order = []

        def runner(node, ctx, emit):
            nid = node["id"]
            order.append(("start", nid))
            active[0] += 1
            peak[0] = max(peak[0], active[0])
            time.sleep(0.05)
            active[0] -= 1
            order.append(("end", nid))
            return {"ok": True, "answer": "A-" + nid, "name": nid,
                    "lanes": {nid: {"status": "done"}},
                    "attempts": [], "tokens": 1, "ms": 50}

        plan = {"nodes": [
            {"id": "a", "depends_on": []},
            {"id": "b", "depends_on": []},
            {"id": "c", "depends_on": ["a", "b"]},
        ], "max_parallel": 2}
        out = run_plan(plan, runner)
        self.assertTrue(out["ok"])
        self.assertLessEqual(peak[0], 2)
        self.assertEqual(order[-1], ("end", "c"))
        self.assertTrue(out["answer"].endswith("A-c"))

    def test_coordinator_failure_skips_dependent(self):
        def runner(node, ctx, emit):
            if node["id"] == "a":
                return {"ok": False, "answer": "", "name": "a", "lanes": {},
                        "attempts": [], "tokens": 0, "ms": 1}
            return {"ok": True, "answer": "B", "name": node["id"],
                    "lanes": {}, "attempts": [], "tokens": 0, "ms": 1}

        out = run_plan({"nodes": [{"id": "a", "depends_on": []},
                                  {"id": "b", "depends_on": ["a"]}]},
                       runner)
        self.assertFalse(out["ok"])
        self.assertIn("b", out["meta"]["orchestration"]["skipped"])

    def test_pipeline_shadow_records_plan(self):
        root = Path(tempfile.mkdtemp())
        out = dgtf_arch.run("你好", ctx={"run_id": "orch-shadow",
                                         "orchestration": "shadow",
                                         "full_power": False},
                            registry=reg(), root=root)
        arch = out.get("arch") or {}
        self.assertEqual(arch["orchestration"]["mode"], "shadow")
        self.assertTrue(arch["orchestration"]["plan"]["nodes"])
        self.assertTrue(arch.get("task_profile"))
        self.assertEqual(out["answer"], "固定答案")


if __name__ == "__main__":
    unittest.main()
