# -*- coding: utf-8 -*-
import tempfile
import unittest
from pathlib import Path

from dgtf_super_agent.src import backend_dispatch as bd
from dgtf_super_agent.src import executor_port
from dgtf_super_agent.src import full_autonomy
from dgtf_super_agent.src.dgtf_arch import oracle


class Fake(bd.BackendPort):
    kind = bd.KIND_CHAT
    name = "remote"

    def available(self, ctx):
        return True, ""

    def run(self, task, ctx, emit=None):
        return bd.BackendResult(True, answer="固定答案")


def reg():
    r = bd.BackendRegistry()
    r.register(Fake())
    return r


class TestFullAutonomy(unittest.TestCase):
    def test_full_routing(self):
        d = oracle.decide(
            {"task": "请接管项目：查看文件并运行测试",
             "ctx": {"autonomy": "full"}, "root": ".", "permission": "workspace-write"},
            reg())
        self.assertEqual(d["engine"], "agent_loop")
        self.assertEqual(d["autonomy"], "full")
        self.assertTrue(d["full_access"])
        chat = oracle.decide({"task": "你好", "ctx": {"autonomy": "full"},
                              "root": ".", "permission": "workspace-write"}, reg())
        self.assertEqual(chat["engine"], "backend_chain")
        date = oracle.decide({"task": "今天日期是多少", "ctx": {"autonomy": "full"},
                              "root": ".", "permission": "workspace-write"}, reg())
        self.assertEqual(date["engine"], "backend_chain")
        self.assertEqual(date["capability_class"], "answer")
        deep = oracle.decide({"task": "请做深度研究并给出完整报告",
                              "ctx": {"autonomy": "full"}, "root": ".",
                              "permission": "workspace-write"}, reg())
        self.assertEqual(deep["engine"], "dgtf_native")

    def test_mission_config(self):
        root = Path(tempfile.mkdtemp())
        try:
            row = full_autonomy.start_takeover(
                "接管项目", project_root=root, start_worker=False, max_wall=30)
            self.assertEqual(row["permission"], "workspace-write")
            cfg = row["config"]
            self.assertEqual(cfg["autonomy"], "full")
            self.assertTrue(cfg["allow_web"])
            self.assertIn("*", cfg["allowed_tools"])
            self.assertTrue(cfg["full_access"])
            self.assertEqual(full_autonomy.status(root)["total"], 1)
        finally:
            import shutil
            shutil.rmtree(root, ignore_errors=True)

    def test_executor_full_alias(self):
        ex = executor_port.pick({"permission": "full", "executor": "local"})
        self.assertIsNotNone(ex)
        ctx = executor_port._state_to_ctx({"permission": "full"}, 30)
        self.assertEqual(ctx["autonomy"], "full")
        self.assertEqual(ctx["permission"], "workspace-write")


if __name__ == "__main__":
    unittest.main()
