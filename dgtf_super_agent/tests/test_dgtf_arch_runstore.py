# -*- coding: utf-8 -*-
import json
import tempfile
import unittest
from pathlib import Path

from dgtf_engine.sa.arch import runstore


class TestRunStore(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.base = self.root / "dgtf_memory" / "super_agent_runs" / "sa-1"
        self.base.mkdir(parents=True)
        arch = {"schema": "x", "run_id": "sa-1", "task": "t", "status": "pass",
                "stop_reason": "ok", "created_at": 1.0, "finished_at": 2.0,
                "answer": "answer", "engine": {"backend": "remote"},
                "decision": {"engine": "backend_chain"},
                "publication": {"published": True, "dir": str(self.base)},
                "audit": {"status": "pass"}}
        (self.base / "run.json").write_text(json.dumps(arch), encoding="utf-8")
        (self.base / "answer.md").write_text("answer", encoding="utf-8")
        legacy = self.root / "runs" / "v2main"
        legacy.mkdir(parents=True)
        (legacy / "agent-1.json").write_text(json.dumps({
            "run_id": "agent-1", "task": "old", "status": "done",
            "answer": "old-answer", "schema": "meta_dgtf_agent.stateful_chain.v1"}),
            encoding="utf-8")

    def test_list_read_stats_health(self):
        rows = runstore.list_runs(self.root)
        self.assertEqual(len(rows), 2)
        self.assertTrue(any(r["id"] == "sa-1" for r in rows))
        self.assertEqual(runstore.read_run(self.root, "sa-1")["task"], "t")
        st = runstore.stats(self.root)
        self.assertEqual(st["total"], 2)
        self.assertEqual(st["legacy"], 1)
        self.assertTrue(runstore.health(self.root)["ok"])

    def test_export_and_missing(self):
        out = runstore.export(self.root, "sa-1")
        self.assertTrue(out["ok"])
        self.assertTrue(out["artifacts"])
        self.assertFalse(runstore.detail(self.root, "nope")["ok"])


if __name__ == "__main__":
    unittest.main()
