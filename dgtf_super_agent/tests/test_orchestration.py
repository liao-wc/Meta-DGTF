# -*- coding: utf-8 -*-
import unittest

from dgtf_super_agent.src import orchestration as orch


class TestOrchestration(unittest.TestCase):
    def test_policy_parallel(self):
        p = orch.policy()
        self.assertEqual(p["mode"], "parallel")
        self.assertEqual(p["max_children"], 3)
        self.assertTrue(p["restore_main"])

    def test_plan_limits_children(self):
        plan = orch.plan("t", [{"session_id": "s1", "name": "子1"},
                               {"session_id": "s2", "name": "子2"},
                               {"session_id": "s3", "name": "子3"},
                               {"session_id": "s4", "name": "子4"}])
        self.assertEqual(len(plan["children"]), 3)
        self.assertTrue(plan["parallel"])
        self.assertIn("dispatch_parallel", plan["steps"])
        self.assertEqual(plan["children"][0]["name"], "子1")

    def test_state_running_and_idle(self):
        run = orch.state_snapshot(pending=1, dispatch_active=True,
                                  children=[{"name": "子1"}])
        self.assertEqual(run["state"], "running")
        self.assertTrue(run["dispatch_active"])
        idle = orch.state_snapshot(pending=0, latest={})
        self.assertEqual(idle["state"], "idle")
        done = orch.state_snapshot(pending=0,
                                   latest={"acceptance": {"four_party": True}})
        self.assertEqual(done["state"], "done")


if __name__ == "__main__":
    unittest.main()
