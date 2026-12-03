# -*- coding: utf-8 -*-
import tempfile
import time
import unittest
from pathlib import Path

from dgtf_engine.sa import backend_dispatch as bd
from dgtf_super_agent.src import dgtf_arch
from dgtf_super_agent.src.dgtf_arch.coordination import (build_profile,
                                                         build_plan,
                                                         select_engine)
from dgtf_super_agent.src.dgtf_arch.coordination.coordinator import run_plan
from dgtf_super_agent.src.dgtf_native.executor import ReferenceExecutor
from dgtf_super_agent.src.dgtf_native.tool_broker import collect as tool_collect
from dgtf_super_agent.src.dgtf_native.tool_broker import read_file as tool_read
from dgtf_super_agent.src.dgtf_arch.coordination import feedback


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
        deep = build_plan({"task": "请深度研究并给出证据，同时分析两个方案"},
                          reg(), ctx={"orchestration": "auto"})
        self.assertEqual(len(deep["nodes"]), 2)
        self.assertEqual(deep["nodes"][0]["engine"], "dgtf_native")
        self.assertEqual(deep["nodes"][1]["engine"], "backend_chain")
        self.assertEqual(deep["nodes"][1]["depends_on"], ["n1"])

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

    def test_pipeline_auto_runs_two_nodes(self):
        root = Path(tempfile.mkdtemp())
        try:
            out = dgtf_arch.run(
                "请深度研究并给出证据，同时分析两个方案",
                ctx={"run_id": "orch-auto", "orchestration": "auto",
                     "native_policy": "takeover", "permission": "read-only",
                     "native_executor": ReferenceExecutor(),
                     "native_cache": False, "full_power": False},
                registry=reg(), root=root)
            arch = out.get("arch") or {}
            self.assertEqual(arch["orchestration"]["mode"], "auto")
            nodes = arch["orchestration"]["nodes"]
            self.assertEqual(len(nodes), 2)
            self.assertTrue(all(n.get("ok") for n in nodes))
            self.assertEqual((arch.get("engine") or {}).get("name"),
                             "orchestration")
            self.assertTrue(out["answer"])
        finally:
            import shutil
            shutil.rmtree(root, ignore_errors=True)

    def test_coordinator_fallback_answers(self):
        def runner(node, ctx, emit):
            if node["id"] == "fallback":
                return {"ok": True, "answer": "降级答案", "name": "fallback",
                        "lanes": {}, "attempts": [], "tokens": 0, "ms": 1}
            return {"ok": False, "answer": "", "name": node["id"],
                    "lanes": {}, "attempts": [], "tokens": 0, "ms": 1}

        out = run_plan({"nodes": [{"id": "n1", "depends_on": []}],
                        "fallback_engine": "backend_chain",
                        "profile": {"task": "研究任务"}}, runner)
        self.assertTrue(out["ok"])
        self.assertEqual(out["answer"], "降级答案")
        self.assertIn("fallback", [n["id"] for n in out["meta"]["orchestration"]["nodes"]])

    def test_native_tool_broker_readonly(self):
        root = Path(tempfile.mkdtemp())
        try:
            (root / "README.md").write_text(
                "编排说明：Coordination Plane 动态协调。\n",
                encoding="utf-8")
            (root / ".env").write_text("SECRET=1\n", encoding="utf-8")
            rows = tool_collect("查看 README 中的编排说明", root)
            self.assertTrue(rows)
            self.assertIn("README.md", rows[0]["url"])
            self.assertEqual(tool_read(root, ".env")["ok"], False)
            self.assertEqual(tool_read(root, "../outside.txt")["ok"], False)
        finally:
            import shutil
            shutil.rmtree(root, ignore_errors=True)

    def test_feedback_numeric_priors(self):
        root = Path(tempfile.mkdtemp())
        try:
            prof = {"intent": "decision"}
            for _ in range(3):
                feedback.record(prof, "dgtf_native",
                                {"ok": True, "ms": 10}, root)
            stats = feedback.priors(root)
            self.assertEqual(stats[("decision", "dgtf_native")]["n"], 3)
            self.assertGreater(feedback.adjustment("dgtf_native", prof, root), 0)
            self.assertEqual(feedback.adjustment("agent_loop", prof, root), 0)
        finally:
            import shutil
            shutil.rmtree(root, ignore_errors=True)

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
