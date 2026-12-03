# -*- coding: utf-8 -*-
import json
import tempfile
import unittest
from pathlib import Path

from dgtf_engine.sa.autonomy.goal_store import GoalStore


class TestGoalRecovery(unittest.TestCase):
    def test_stale_active_requeued_or_failed(self):
        td = Path(tempfile.mkdtemp())
        store = GoalStore(td)
        g = store.add("old goal")
        store.start(g["id"])
        path = td / "dgtf_memory" / "autonomy" / "goals.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        for row in data["goals"]:
            if row["id"] == g["id"]:
                row["heartbeat_at"] = "2020-01-01T00:00:00"
                row["updated_at"] = "2020-01-01T00:00:00"
                row["owner_pid"] = 999999
        path.write_text(json.dumps(data), encoding="utf-8")
        store2 = GoalStore(td)
        rec = store2.recover_stale(max_age_s=1)
        self.assertEqual(len(rec), 1)
        row = store2.get(g["id"])
        self.assertIn(row["status"], ("pending", "failed"))
        self.assertNotIn("owner_pid", row)
        self.assertIn("recovered_stale", row.get("last_error") + " ".join(row.get("evidence") or []))

    def test_fresh_active_not_recovered(self):
        td = Path(tempfile.mkdtemp())
        store = GoalStore(td)
        g = store.add("fresh")
        store.start(g["id"])
        rec = store.recover_stale(max_age_s=3600)
        self.assertEqual(rec, [])


if __name__ == "__main__":
    unittest.main()
