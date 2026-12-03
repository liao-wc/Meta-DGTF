# -*- coding: utf-8 -*-
import tempfile
import threading
import unittest

from dgtf_super_agent.src import team_tasks as tt


class TestTeamTasks(unittest.TestCase):
    def test_create_claim_complete(self):
        with tempfile.TemporaryDirectory() as td:
            a = tt.create(td, "任务 A", owner="alice")
            self.assertTrue(a["id"].startswith("task-"))
            rows = tt.ls(td)["tasks"]
            self.assertEqual(len(rows), 1)
            got = tt.claim(td, a["id"], "alice", expected_revision=a["revision"])
            self.assertTrue(got["ok"])
            self.assertEqual(got["task"]["status"], "claimed")
            done = tt.complete(td, a["id"], "alice", "完成",
                               expected_revision=got["task"]["revision"])
            self.assertTrue(done["ok"])
            self.assertEqual(done["task"]["status"], "done")

    def test_blocked_by_dependency(self):
        with tempfile.TemporaryDirectory() as td:
            a = tt.create(td, "A")
            b = tt.create(td, "B", blocked_by=[a["id"]])
            bad = tt.claim(td, b["id"], "alice")
            self.assertFalse(bad["ok"])
            self.assertEqual(bad["error"], "blocked")
            aa = tt.claim(td, a["id"], "alice")
            tt.complete(td, a["id"], "alice", "ok",
                        expected_revision=aa["task"]["revision"])
            good = tt.claim(td, b["id"], "alice")
            self.assertTrue(good["ok"])

    def test_cas_revision_and_owner(self):
        with tempfile.TemporaryDirectory() as td:
            a = tt.create(td, "A")
            c = tt.claim(td, a["id"], "alice")
            stale = tt.complete(td, a["id"], "alice", "x",
                                expected_revision=a["revision"])
            self.assertFalse(stale["ok"])
            self.assertEqual(stale["error"], "stale_revision")
            wrong = tt.complete(td, a["id"], "bob", "x",
                                expected_revision=c["task"]["revision"])
            self.assertFalse(wrong["ok"])
            self.assertEqual(wrong["error"], "not_owner")

    def test_ready_and_concurrent_claim(self):
        with tempfile.TemporaryDirectory() as td:
            a = tt.create(td, "A")
            self.assertEqual(len(tt.ready(td, owner="alice")), 1)
            results = []
            def _claim():
                results.append(tt.claim(td, a["id"], "alice"))
            threads = [threading.Thread(target=_claim) for _ in range(4)]
            for t in threads:
                t.start()
            for t in threads:
                t.join()
            self.assertEqual(sum(1 for r in results if r.get("ok")), 1)

    def test_invalid_create(self):
        with tempfile.TemporaryDirectory() as td:
            self.assertEqual(tt.create(td, ""), {})

    def test_agent_tool_integration(self):
        from dgtf_engine.sa.autonomous import AutonomousPhaseExecutor

        class T:
            root = "."
            permission = "read-only"
            def specs(self):
                return []

        with tempfile.TemporaryDirectory() as td:
            class TT(T):
                root = td
            ex = AutonomousPhaseExecutor(None, TT(), "团队任务测试",
                                         lambda ev: None, profile="standard")
            names = [x["function"]["name"] for x in ex._tool_list("1")]
            self.assertIn("team_task", names)
            fast = AutonomousPhaseExecutor(None, TT(), "x", lambda ev: None,
                                           profile="fast")
            self.assertNotIn("team_task",
                             [x["function"]["name"] for x in fast._tool_list("1")])
            made = ex._team_task({"action": "create", "title": "研究"})
            self.assertTrue(made["ok"])
            tid = made["output"]["id"]
            listed = ex._team_task({"action": "list"})
            self.assertGreaterEqual(listed["output"]["total"], 1)
            claimed = ex._team_task({"action": "claim", "task_id": tid})
            self.assertTrue(claimed["ok"])
            completed = ex._team_task({"action": "complete", "task_id": tid,
                                       "result": "done",
                                       "expected_revision": claimed["output"]["task"]["revision"]})
            self.assertTrue(completed["ok"])
            self.assertEqual(completed["output"]["task"]["status"], "done")


if __name__ == "__main__":
    unittest.main()
