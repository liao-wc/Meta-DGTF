# -*- coding: utf-8 -*-
import json
import tempfile
import time
import unittest
from pathlib import Path

from dgtf_engine.sa.workflow_job_store import (
    append, clear, clear_live, heartbeat, is_live, job_store_path,
    list_recent, reconcile)


class TestWorkflowJobStore(unittest.TestCase):
    def test_append_and_list(self):
        with tempfile.TemporaryDirectory() as td:
            p = job_store_path(td)
            append({"id": "wf-1", "owner": "o1", "status": "running",
                    "tasks": 2, "stages": ["a", "b"], "created_at": 1.0}, root=td)
            append({"id": "wf-2", "owner": "o1", "status": "done",
                    "tasks": 1, "stages": ["a"], "created_at": 2.0,
                    "finished_at": 3.0,
                    "result": {"count": 1, "output": "large-output-not-persisted"}},
                   root=td)
            rows = list_recent(10, root=td)
            self.assertEqual([x["job_id"] for x in rows], ["wf-1", "wf-2"])
            self.assertEqual(rows[1]["status"], "done")
            self.assertEqual(rows[1]["count"], 1)
            raw = p.read_text(encoding="utf-8")
            self.assertNotIn("large-output-not-persisted", raw)
            self.assertTrue(raw.endswith("\n"))

    def test_limit_and_clear(self):
        with tempfile.TemporaryDirectory() as td:
            for i in range(8):
                append({"id": "wf-%d" % i, "status": "done"}, root=td)
            self.assertEqual(len(list_recent(3, root=td)), 3)
            clear(root=td)
            self.assertEqual(list_recent(10, root=td), [])

    def test_no_row_created_at_ok(self):
        with tempfile.TemporaryDirectory() as td:
            rec = append({"job_id": "wf-x", "status": "cancelled"}, root=td)
            self.assertEqual(rec["job_id"], "wf-x")
            self.assertEqual(list_recent(1, root=td)[0]["status"], "cancelled")

    def test_reconcile_stale_running(self):
        with tempfile.TemporaryDirectory() as td:
            append({"id": "wf-old", "status": "running", "boot": "old-process",
                    "created_at": time.time() - 3600}, root=td)
            append({"id": "wf-new", "status": "running",
                    "created_at": time.time()}, root=td)
            self.assertEqual(reconcile(max_age_s=600, root=td), 1)
            rows = list_recent(10, root=td)
            latest = {}
            for r in rows:
                latest[r["job_id"]] = r
            self.assertEqual(latest["wf-old"]["status"], "stale")
            self.assertEqual(latest["wf-old"]["error"], "process_lost")
            self.assertEqual(latest["wf-new"]["status"], "running")
            self.assertEqual(reconcile(max_age_s=600, root=td), 0)

    def test_live_pid_is_not_reconciled(self):
        with tempfile.TemporaryDirectory() as td:
            append({"id": "wf-live", "status": "running",
                    "created_at": time.time() - 3600}, root=td)
            self.assertEqual(reconcile(max_age_s=600, root=td), 0)
            rows = list_recent(5, root=td)
            self.assertEqual({r["job_id"]: r for r in rows}["wf-live"]["status"],
                             "running")

    def test_heartbeat_keeps_cross_process_job_alive(self):
        with tempfile.TemporaryDirectory() as td:
            append({"id": "wf-hb", "status": "running", "boot": "other-process",
                    "created_at": time.time() - 3600}, root=td)
            self.assertTrue(heartbeat(td, "wf-hb"))
            self.assertTrue(is_live(td, "wf-hb"))
            self.assertEqual(reconcile(max_age_s=1, root=td), 0)
            clear_live(td, "wf-hb")
            self.assertFalse(is_live(td, "wf-hb"))
            self.assertEqual(reconcile(max_age_s=1, root=td), 1)

    def test_stale_heartbeat_does_not_keep_job_alive(self):
        with tempfile.TemporaryDirectory() as td:
            append({"id": "wf-hb2", "status": "running", "boot": "other-process",
                    "created_at": time.time() - 3600}, root=td)
            p = Path(td) / "dgtf_memory" / "agent_console" / "workflow_live" / "wf-hb2.json"
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(json.dumps({"job_id": "wf-hb2", "ts": time.time() - 9999}),
                         encoding="utf-8")
            self.assertFalse(is_live(td, "wf-hb2"))
            self.assertEqual(reconcile(max_age_s=1, root=td), 1)

    def test_finished_job_notifies_external_outbox(self):
        with tempfile.TemporaryDirectory() as td:
            append({"id": "wf-ok", "owner": "o", "status": "done",
                    "tasks": 2, "created_at": time.time(),
                    "finished_at": time.time(),
                    "result": {"count": 2}}, root=td)
            p = Path(td) / "dgtf_memory" / "autonomy" / "outbox_external.jsonl"
            self.assertTrue(p.is_file())
            rec = json.loads(p.read_text(encoding="utf-8").splitlines()[-1])
            self.assertEqual(rec["event"], "goal_done")
            self.assertEqual(rec["payload"]["job_id"], "wf-ok")
            self.assertEqual(rec["payload"]["count"], 2)

    def test_running_job_does_not_notify(self):
        with tempfile.TemporaryDirectory() as td:
            append({"id": "wf-run", "status": "running"}, root=td)
            p = Path(td) / "dgtf_memory" / "autonomy" / "outbox_external.jsonl"
            self.assertFalse(p.exists())


if __name__ == "__main__":
    unittest.main()
