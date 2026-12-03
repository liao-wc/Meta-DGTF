# -*- coding: utf-8 -*-
import threading
import time
import unittest

from dgtf_super_agent.src.workflow_engine import (
    WorkflowError, parallel, run_pipeline)


class TestWorkflowEngine(unittest.TestCase):
    def test_pipeline_per_item_chaining(self):
        seen = []
        def run(item, stage, prev, idx):
            seen.append((item, stage["name"], idx))
            return (prev or "") + "|" + stage["name"] + ":" + str(item)
        rows = run_pipeline(["a", "b"], [{"name": "one"}, {"name": "two"}], run,
                            max_workers=2)
        self.assertEqual(len(rows), 2)
        self.assertTrue(all(r["ok"] for r in rows))
        self.assertTrue(rows[0]["output"].endswith("one:a|two:a"))
        self.assertEqual(len(seen), 4)

    def test_pipeline_stage_error_drops_item(self):
        def run(item, stage, prev, idx):
            if item == "bad":
                raise ValueError("boom")
            return "ok:" + str(item)
        rows = run_pipeline(["good", "bad"], [{"name": "s"}], run)
        by = {r["item"]: r for r in rows}
        self.assertTrue(by["good"]["ok"])
        self.assertFalse(by["bad"]["ok"])
        self.assertIn("ValueError", by["bad"]["error"])

    def test_pipeline_requires_stages(self):
        with self.assertRaises(WorkflowError):
            run_pipeline(["a"], [], lambda *a: "x")

    def test_parallel_keeps_order_and_drops_errors(self):
        def slow(v):
            time.sleep(0.02)
            return v
        rows = parallel([lambda: slow(1), lambda: (_ for _ in ()).throw(ValueError("x")),
                         lambda: slow(3)])
        self.assertEqual(rows[0], 1)
        self.assertIsNone(rows[1])
        self.assertEqual(rows[2], 3)

    def test_cancel_event_stops_before_stage(self):
        ev = threading.Event()
        ev.set()
        seen = []
        rows = run_pipeline(["a"], [{"name": "s1"}, {"name": "s2"}],
                            lambda *a: seen.append(1) or "x", cancel_event=ev)
        self.assertFalse(rows[0]["ok"])
        self.assertEqual(rows[0]["error"], "cancelled")
        self.assertEqual(seen, [])

    def test_phase_and_log_callbacks(self):
        phases, logs = [], []
        run_pipeline(["a"], [{"name": "p1"}, {"name": "p2"}],
                     lambda item, st, prev, idx: "x",
                     phase=phases.append, log=logs.append)
        self.assertIn("p1", phases)
        self.assertIn("p2", phases)
        self.assertTrue(logs)

    def test_executor_workflow_delegate(self):
        from dgtf_engine.sa.autonomous import AutonomousPhaseExecutor
        events = []

        class T:
            root = "."
            permission = "workspace-write"
            def specs(self):
                return []

        ex = AutonomousPhaseExecutor(None, T(), "x", events.append,
                                     profile="standard")
        ex._delegate_task = lambda args, phase="all": {
            "ok": True, "output": "done:" + str(args.get("task") or "")[:20]}
        out = ex._workflow_delegate({
            "tasks": ["a", "b"],
            "stages": [{"name": "研究", "instruction": "read"},
                       {"name": "交付", "instruction": "write"}]})
        self.assertTrue(out["ok"])
        self.assertEqual(out["count"], 2)
        self.assertEqual(len(out["output"][0]["stages"]), 2)
        kinds = [e.get("type") for e in events]
        self.assertIn("workflow", kinds)
        self.assertIn("workflow_phase", kinds)

    def test_executor_background_workflow_job(self):
        import shutil
        import tempfile
        from dgtf_engine.sa.autonomous import AutonomousPhaseExecutor

        td = tempfile.mkdtemp()
        self.addCleanup(lambda: shutil.rmtree(td, True))

        class T:
            root = td
            permission = "workspace-write"
            def specs(self):
                return []

        ex = AutonomousPhaseExecutor(None, T(), "x", lambda ev: None,
                                     profile="standard")
        ex._delegate_task = lambda args, phase="all": {"ok": True, "output": "ok"}
        started = ex._workflow_delegate({
            "tasks": ["a"], "stages": [{"name": "s", "instruction": "do"}],
            "background": True})
        self.assertTrue(started["ok"])
        self.assertTrue(started["job_id"].startswith("wf-"))
        job = None
        for _ in range(100):
            out = ex._workflow_jobs_tool({"action": "get",
                                          "job_id": started["job_id"]})
            job = out.get("output") or {}
            if job.get("status") != "running":
                break
            time.sleep(0.01)
        self.assertIn(job.get("status"), ("done", "failed"))
        self.assertEqual(job.get("status"), "done")
        listed = ex._workflow_jobs_tool({"action": "list"})
        self.assertEqual(listed["count"], 1)
        self.assertEqual(listed["owner"], ex.workflow_owner)
        self.assertEqual(ex._workflow_jobs_tool(
            {"action": "get", "job_id": "no-such"})["error"], "job_not_found")
        from dgtf_super_agent.src.job_registry import get as _job_get
        reg = _job_get(td, started["job_id"])
        self.assertEqual(reg.get("status"), "done")
        self.assertEqual(reg.get("kind"), "workflow")


if __name__ == "__main__":
    unittest.main()
