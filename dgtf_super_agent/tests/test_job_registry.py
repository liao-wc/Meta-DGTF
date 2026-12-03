# -*- coding: utf-8 -*-
import tempfile
import unittest

from dgtf_super_agent.src import job_registry as jr


class TestJobRegistry(unittest.TestCase):
    def test_create_update_get(self):
        with tempfile.TemporaryDirectory() as td:
            j = jr.create(td, kind="workflow", owner="o1",
                          title="job", job_id="wf-1",
                          meta={"tasks": 2})
            self.assertEqual(j["id"], "wf-1")
            self.assertEqual(j["status"], "running")
            upd = jr.update(td, "wf-1", "done", result="ok")
            self.assertEqual(upd["status"], "done")
            self.assertGreater(upd["finished_at"], 0)
            got = jr.get(td, "wf-1")
            self.assertEqual(got["result"], "ok")
            self.assertEqual(got["meta"]["tasks"], 2)

    def test_list_filter_and_cancel(self):
        with tempfile.TemporaryDirectory() as td:
            jr.create(td, owner="a", job_id="j-a")
            jr.create(td, owner="b", job_id="j-b")
            jr.update(td, "j-b", "done", result="ok")
            out = jr.list_jobs(td, status="done")
            self.assertEqual([j["id"] for j in out["jobs"]], ["j-b"])
            out2 = jr.list_jobs(td, owner="a")
            self.assertEqual([j["id"] for j in out2["jobs"]], ["j-a"])
            c = jr.cancel(td, "j-a", "stop")
            self.assertTrue(c["ok"])
            self.assertEqual(c["job"]["status"], "cancelled")

    def test_duplicate_job_id_returns_existing(self):
        with tempfile.TemporaryDirectory() as td:
            a = jr.create(td, job_id="same", title="one")
            b = jr.create(td, job_id="same", title="two")
            self.assertEqual(a["id"], b["id"])
            self.assertEqual(b["title"], "one")

    def test_shell_job_registered_and_completed(self):
        from dgtf_engine.sa.autonomous import WorkspaceTools
        with tempfile.TemporaryDirectory() as td:
            tools = WorkspaceTools(td, "workspace-write")
            try:
                out = tools.call("run_shell", {"command": "echo hi",
                                               "background": True})
                self.assertTrue(out.get("ok"))
                jid = out.get("job_id")
                self.assertTrue(jid.startswith("sh-"))
                self.assertEqual(jr.get(td, jid)["kind"], "shell")
                for _ in range(30):
                    got = tools.call("shell_output",
                                     {"job_id": jid, "wait_seconds": 1})
                    if not got.get("running"):
                        break
                self.assertEqual(jr.get(td, jid)["status"], "done")
            finally:
                tools.close()


if __name__ == "__main__":
    unittest.main()
