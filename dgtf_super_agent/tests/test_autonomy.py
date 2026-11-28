# -*- coding: utf-8 -*-
import tempfile
import unittest
from pathlib import Path

from dgtf_super_agent.src.autonomy.goal_store import GoalStore
from dgtf_super_agent.src.autonomy.loop import AutonomyLoop
from dgtf_super_agent.src.autonomy.policy import Policy


class TestAutonomyP0(unittest.TestCase):
    def test_ten_goals_unattended(self):
        with tempfile.TemporaryDirectory() as td:
            store = GoalStore(td)
            for i in range(10):
                store.add("P0-goal-%d" % i, "verify loop %d" % i,
                          priority=1, source="test")
            loop = AutonomyLoop(td, tests="",
                                runner=lambda action: {"ok": True,
                                                        "answer": "done",
                                                        "elapsed_s": 0.01})
            for _ in range(10):
                loop.tick()
            store.reload()
            goals = store.goals()
            self.assertEqual(sum(1 for g in goals if g["status"] == "done"), 10)
            self.assertTrue((Path(td) / "dgtf_memory" / "autonomy"
                             / "memory.jsonl").is_file())
            self.assertEqual(loop.memory.stats()["total"], 10)

    def test_failure_retries_then_fails(self):
        with tempfile.TemporaryDirectory() as td:
            store = GoalStore(td)
            g = store.add("failing-goal", "must fail", priority=1,
                          max_attempts=2)
            loop = AutonomyLoop(td, tests="",
                                runner=lambda action: {"ok": False,
                                                        "error": "boom"})
            loop.tick()
            store.reload()
            self.assertEqual(store.get(g["id"])["status"], "pending")
            loop.tick()
            store.reload()
            self.assertEqual(store.get(g["id"])["status"], "failed")

    def test_policy_proposes_from_anomaly(self):
        with tempfile.TemporaryDirectory() as td:
            store = GoalStore(td)
            p = Policy(td)
            sensors = {"anomalies": [{"kind": "acceptance_failed",
                                       "severity": "high",
                                       "detail": "x"}]}
            rows = p.propose(store, sensors)
            self.assertEqual(len(rows), 1)
            self.assertIn("验收", rows[0]["title"])
            again = p.propose(store, sensors)
            self.assertEqual(again, [])

    def test_worktree_create_discard(self):
        import subprocess
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            subprocess.run(["git", "init", "-q"], cwd=str(root), check=True)
            subprocess.run(["git", "config", "user.email", "t@t"], cwd=str(root))
            subprocess.run(["git", "config", "user.name", "t"], cwd=str(root))
            subprocess.run(["git", "config", "commit.gpgsign", "false"], cwd=str(root))
            (root / "a.txt").write_text("a", encoding="utf-8")
            subprocess.run(["git", "add", "."], cwd=str(root), check=True)
            env = __import__("os").environ.copy()
            env.update({"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t",
                        "GIT_COMMITTER_NAME": "t",
                        "GIT_COMMITTER_EMAIL": "t@t"})
            subprocess.run(["git", "-c", "commit.gpgsign=false",
                            "commit", "-qm", "init"], cwd=str(root),
                           check=True, env=env)
            from dgtf_super_agent.src.autonomy.worktree import WorktreeManager
            wt = WorktreeManager(root)
            one = wt.create("test")
            self.assertTrue(one.get("ok"), one)
            self.assertTrue(Path(one["path"]).is_dir())
            done = wt.discard(one)
            self.assertTrue(done.get("ok"))
            self.assertFalse(Path(one["path"]).is_dir())

    def test_review_gate(self):
        from dgtf_super_agent.src.autonomy.review import Reviewer
        self.assertTrue(Reviewer(required=False).review(
            {}, {}, {})["ok"])
        self.assertFalse(Reviewer(required=True).review(
            {}, {}, {})["ok"])
        out = Reviewer(required=True).review(
            {"title": "x"}, {}, {"evidence": ["a"]}, use_model=False)
        self.assertTrue(out["ok"])

    def test_verifier_requires_output_file(self):
        from dgtf_super_agent.src.autonomy.verifier import Verifier
        with tempfile.TemporaryDirectory() as td:
            v = Verifier(td)
            goal = {"title": "写报告",
                    "objective": "写入 docs/reports/auto_test.md"}
            bad = v.verify(goal, {"ok": True, "answer": "done"})
            self.assertFalse(bad["ok"])
            out = Path(td) / "docs" / "reports"
            out.mkdir(parents=True)
            (out / "auto_test.md").write_text("已写入 docs/reports/auto_test.md",
                                              encoding="utf-8")
            good = v.verify(goal, {"ok": True, "answer": "done"})
            self.assertTrue(good["ok"], good)
            (out / "auto_test.md").write_text("无法判定，未写入", encoding="utf-8")
            refused = v.verify(goal, {"ok": True, "answer": "done"})
            self.assertFalse(refused["ok"])

    def test_p2_self_modify_worktree_merge(self):
        import os
        import subprocess
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            subprocess.run(["git", "init", "-q"], cwd=str(root), check=True)
            subprocess.run(["git", "config", "user.email", "t@t"], cwd=str(root))
            subprocess.run(["git", "config", "user.name", "t"], cwd=str(root))
            subprocess.run(["git", "config", "commit.gpgsign", "false"], cwd=str(root))
            (root / "a.txt").write_text("a", encoding="utf-8")
            subprocess.run(["git", "add", "."], cwd=str(root), check=True)
            env = os.environ.copy()
            env.update({"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t",
                        "GIT_COMMITTER_NAME": "t",
                        "GIT_COMMITTER_EMAIL": "t@t"})
            subprocess.run(["git", "-c", "commit.gpgsign=false",
                            "commit", "-qm", "init"], cwd=str(root),
                           check=True, env=env)
            store = GoalStore(td)
            store.add("P2 self modify test", "修改自身并合并", priority=1,
                      source="test")

            def runner(action):
                r = Path(action["root"])
                (r / "p2.txt").write_text("ok", encoding="utf-8")
                return {"ok": True, "answer": "done", "elapsed_s": 0.01}

            loop = AutonomyLoop(td, tests="", runner=runner,
                                allow_self_modify=True)
            loop.tick()
            store.reload()
            g = store.goals()[0]
            self.assertEqual(g["status"], "done", g)
            self.assertTrue((root / "p2.txt").is_file())

    def test_budget_gate(self):
        from dgtf_super_agent.src.autonomy.review import Budget
        b = Budget(max_wall_s=1, max_tokens=10)
        self.assertTrue(b.check(elapsed_s=0.5, tokens=5)["ok"])
        self.assertFalse(b.check(elapsed_s=2)["ok"])
        self.assertFalse(b.check(tokens=20)["ok"])

    def test_backlog_generation(self):
        from dgtf_super_agent.src.autonomy.backlog import generate
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "a.py").write_text("# TODO: fix this" + chr(10),
                                       encoding="utf-8")
            (root / "docs").mkdir()
            (root / "docs" / "acceptance_latest.json").write_text(
                '{"ok": false, "fail": 1}', encoding="utf-8")
            out = generate(root)
            self.assertGreaterEqual(len(out["goals"]), 2)
            self.assertTrue((root / "dgtf_memory" / "autonomy"
                             / "backlog.json").is_file())

    def test_strategic_parser_and_policy(self):
        from unittest import mock
        from dgtf_super_agent.src.autonomy import policy as policy_mod
        from dgtf_super_agent.src.autonomy import strategic
        text = ('[{"title":"提升覆盖率",'
                '"objective":"给核心模块补测试",'
                '"priority":2,"success_criteria":["覆盖率提升"],'
                '"risk":"low","rationale":"减少回归"}]')
        rows = strategic._extract_array(text)
        clean = strategic._normalize(rows, set())
        self.assertEqual(clean[0]["title"], "提升覆盖率")
        with tempfile.TemporaryDirectory() as td:
            store = GoalStore(td)
            p = policy_mod.Policy(td)
            with mock.patch.object(strategic, "propose",
                                   return_value={"ok": True,
                                                 "goals": clean}):
                g = p.next_goal(store, {"anomalies": []}, None)
            self.assertTrue(g)
            self.assertEqual(g["source"], "model_strategy")

    def test_runtime_optimizer_prefers_fast_tool(self):
        from dgtf_super_agent.src.dgtf_arch.dynamic_orchestrator import DynamicOrchestrator
        from dgtf_super_agent.src.dgtf_arch.orchestration_stats import record, snapshot
        with tempfile.TemporaryDirectory() as td:
            o = DynamicOrchestrator(None, td)
            plan = o.optimize({"mode": "native", "layers": ["1", "all"],
                               "tools": [], "backends": []},
                              "读取 README.md 第一行", {"fast_tool": True})
            self.assertEqual(plan["mode"], "fast_tool")
            disabled = o.optimize({"mode": "native", "layers": ["1"]},
                                  "读取 README.md 第一行",
                                  {"fast_tool": False})
            self.assertEqual(disabled["mode"], "native")
            record(td, {"mode": "fast_tool", "layers": ["1"]}, 2400, True)
            self.assertEqual(snapshot(td)["modes"][0]["mode"], "fast_tool")

    def test_runtime_optimizer_task_classes(self):
        from dgtf_super_agent.src.dgtf_arch.dynamic_orchestrator import DynamicOrchestrator
        with tempfile.TemporaryDirectory() as td:
            o = DynamicOrchestrator(None, td)
            a = o.optimize({"mode": "native", "layers": ["1"],
                            "task_class": "answer"}, "你好", {})
            self.assertEqual(a["mode"], "answer")
            b = o.optimize({"mode": "answer", "layers": [],
                            "task_class": "action"}, "修改 README 并运行测试", {})
            self.assertEqual(b["mode"], "native")
            self.assertIn("all", b["layers"])


if __name__ == "__main__":
    unittest.main()
