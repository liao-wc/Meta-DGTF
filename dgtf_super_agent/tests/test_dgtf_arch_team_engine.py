# -*- coding: utf-8 -*-
import tempfile
import unittest
from pathlib import Path

from dgtf_engine.sa.arch import team_engine


class TestTeamEngine(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())

    def test_queue_priority_and_complete(self):
        a = team_engine.enqueue(self.root, "low", priority=0)
        b = team_engine.enqueue(self.root, "high", priority=9)
        pend = team_engine.pending(self.root)
        self.assertEqual(pend[0]["id"], b["id"])
        team_engine.complete(self.root, b["id"], "done", answer="ok")
        self.assertEqual(team_engine.pending(self.root)[0]["id"], a["id"])
        self.assertEqual(team_engine.stats(self.root)["total"], 2)

    def test_stale_recover(self):
        r = team_engine.enqueue(self.root, "x")
        rows = team_engine._read(self.root)
        rows[0]["status"] = "running"
        rows[0]["started_at"] = 1.0
        team_engine._write(self.root, rows)
        out = team_engine.recover_stale(self.root, max_age_s=1, now=1000.0)
        self.assertEqual(out["recovered"], 1)
        self.assertEqual(team_engine.pending(self.root)[0]["id"], r["id"])

    def test_unify_exact_and_multi(self):
        one = team_engine.unify("q", [{"session_name": "a", "answer": "OK"}])
        self.assertIn("OK", one["unified_answer"])
        self.assertTrue(one["governance"]["preserved_exact"])
        multi = team_engine.unify("q", [
            {"session_name": "a", "answer": "答案A"},
            {"session_name": "b", "answer": "答案B-long"}])
        self.assertIn("答案A", multi["unified_answer"])
        self.assertIn("综合结论", multi["unified_answer"])

    def test_plan(self):
        p = team_engine.plan("q", [{"name": "a"}, {"name": "b"}])
        self.assertEqual(len(p["children"]), 2)
        self.assertTrue(p["parallel"])


if __name__ == "__main__":
    unittest.main()
