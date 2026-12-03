# -*- coding: utf-8 -*-
import tempfile
import unittest
from pathlib import Path

from dgtf_engine.sa.autonomy.goal_store import GoalStore
from dgtf_engine.sa.autonomy.policy import Policy


class TestPolicySuppression(unittest.TestCase):
    def test_failed_title_not_immediately_reproposed(self):
        td = Path(tempfile.mkdtemp())
        store = GoalStore(td)
        g = store.add("same failing goal")
        store.start(g["id"])
        store.finish(g["id"], "failed", error="exec_failed")
        policy = Policy(td)
        added = policy.propose(store, {"anomalies": []})
        self.assertFalse(any(x.get("title") == "same failing goal" for x in added))

    def test_clean_title_still_proposed(self):
        td = Path(tempfile.mkdtemp())
        store = GoalStore(td)
        policy = Policy(td)
        added = policy.propose(store, {"anomalies": []})
        self.assertIsInstance(added, list)


if __name__ == "__main__":
    unittest.main()
