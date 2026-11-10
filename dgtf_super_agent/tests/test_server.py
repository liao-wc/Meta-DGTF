# -*- coding: utf-8 -*-

import json

import tempfile

import threading

import time

import unittest

import urllib.request

from pathlib import Path



from dgtf_super_agent.src.client import AgentClient

from dgtf_super_agent.src.runtime import DryRunExecutor

from dgtf_super_agent.src.team_jobs import TeamJobManager

from dgtf_super_agent.src.server import AgentHTTPServer





class TestServer(unittest.TestCase):

    def setUp(self):

        self.tmp = Path(tempfile.mkdtemp())

        self.srv = AgentHTTPServer(("127.0.0.1", 0), DryRunExecutor(),

                                   state_dir=self.tmp / "state")

        self.port = self.srv.server_address[1]

        self.th = threading.Thread(target=self.srv.serve_forever, daemon=True)

        self.th.start()



    def tearDown(self):

        self.srv.shutdown()

        self.srv.server_close()

        self.th.join(timeout=2)



    def _get(self, path):

        with urllib.request.urlopen("http://127.0.0.1:%s%s" % (self.port, path),

                                    timeout=10) as r:

            return r.status, json.loads(r.read().decode("utf-8"))



    def _post(self, path, body):

        req = urllib.request.Request(

            "http://127.0.0.1:%s%s" % (self.port, path),

            data=json.dumps(body, ensure_ascii=False).encode(),

            headers={"Content-Type": "application/json"}, method="POST")

        with urllib.request.urlopen(req, timeout=10) as r:

            return r.status, json.loads(r.read().decode("utf-8"))



    def test_web_page(self):

        with urllib.request.urlopen("http://127.0.0.1:%s/" % self.port, timeout=10) as r:

            body = r.read().decode("utf-8")

        self.assertEqual(r.status, 200)

        self.assertIn("Meta-DGTF-Agent", body)

        self.assertIn("data-step=\"both\"", body)

        self.assertIn("id=\"approvals\"", body)

        self.assertIn("id=\"team-run\"", body)

        self.assertIn("renderTeam", body)



    def test_client_roundtrip(self):

        c = AgentClient("http://127.0.0.1:%s" % self.port)

        h = c.health()

        self.assertTrue(h["ok"])

        self.assertEqual(h["version"], "V0.10.59")

        job = c.run("客户端测试")

        self.assertEqual(job["status"], "done")

        self.assertEqual(job["report"]["status"], "done")

        rec = self.srv.approvals.request("rm", {"path": "x"})

        self.assertTrue(any(x["id"] == rec["id"] for x in c.approvals()))

        d = c.decide(rec["id"], True)

        self.assertEqual(d["status"], "approved")



    def test_team_endpoint(self):

        class FakeTeam:

            def run(self, question, resume=False):

                return {"schema": "fake.team", "question": question,

                        "total": {"status": "done"}}

        self.srv.team_runner = FakeTeam()

        code, d = self._post("/team/run", {"question": "团队接口"})

        self.assertEqual(code, 200)

        self.assertTrue(d["ok"])

        self.assertEqual(d["team"]["schema"], "fake.team")



    def test_team_async_job(self):

        class FakeTeam:

            def run(self, question, resume=False):

                return {"schema": "fake.team", "question": question,

                        "total": {"status": "done"}}

        fake = FakeTeam()

        self.srv.team_runner = fake

        self.srv.team_jobs = TeamJobManager(fake)

        code, d = self._post("/team/jobs", {"question": "团队异步"})

        self.assertIn(code, (200, 202))

        jid = d["job_id"]

        last = None

        for _ in range(50):

            time.sleep(0.1)

            _c, jd = self._get("/team/jobs/" + jid)

            last = jd["job"]

            if last["status"] in ("done", "error"):

                break

        self.assertEqual(last["status"], "done")

        self.assertEqual(last["team"]["schema"], "fake.team")



    def test_team_blocked_status(self):

        class BlockedTeam:

            def run(self, question, resume=False):

                return {"total": {"status": "blocked",

                                  "stop_reason": "token_budget"}}

        fake = BlockedTeam()

        self.srv.team_runner = fake

        self.srv.team_jobs = TeamJobManager(fake)

        _c, d = self._post("/team/jobs", {"question": "团队阻塞"})

        jid = d["job_id"]

        last = None

        for _ in range(50):

            time.sleep(0.1)

            _c, jd = self._get("/team/jobs/" + jid)

            last = jd["job"]

            if last["status"] in ("done", "error", "blocked", "needs_approval"):

                break

        self.assertEqual(last["status"], "blocked")



    def test_team_approval_resume(self):

        class BlockedTeam:

            def run(self, question, resume=False):

                return {"total": {"status": "blocked",

                                  "stop_reason": "approval_required",

                                  "approval_id": "ap-team"}}

        fake = BlockedTeam()

        self.srv.team_runner = fake

        self.srv.team_jobs = TeamJobManager(fake)

        _c, d = self._post("/team/jobs", {"question": "团队审批"})

        jid = d["job_id"]

        last = None

        for _ in range(50):

            time.sleep(0.1)

            _c, jd = self._get("/team/jobs/" + jid)

            last = jd["job"]

            if last["status"] in ("needs_approval", "error", "done"):

                break

        self.assertEqual(last["status"], "needs_approval")

        # 直接造一条与 fake team approval_id 匹配的待审批记录

        with self.srv.approvals.lock:

            self.srv.approvals.records["ap-team"] = {

                "id": "ap-team", "tool": "rm", "args": {"path": "x"},

                "reason": "test", "status": "pending",

                "created_at": time.time(), "decided_at": None, "note": "",

            }

        _c, ad = self._post("/approvals/ap-team/approve", {})

        self.assertEqual(_c, 200)

        self.assertTrue(ad["resumed_team_job_id"])



    def test_approvals_api(self):

        rec = self.srv.approvals.request("rm", {"path": "x"}, "test")

        code, d = self._get("/approvals?status=pending")

        self.assertEqual(code, 200)

        self.assertTrue(any(x["id"] == rec["id"] for x in d["approvals"]))

        code, d = self._post("/approvals/" + rec["id"] + "/approve", {})

        self.assertEqual(code, 200)

        self.assertEqual(d["approval"]["status"], "approved")



    def test_approval_auto_resume(self):

        # 真实 approval 流程中 blocked job 已留下 checkpoint；这里先造一个。

        self.srv.service.run("审批任务")

        rec = self.srv.approvals.request("rm", {"path": "x"}, "auto")

        with self.srv.jobs.lock:

            self.srv.jobs.jobs["old-" + rec["id"]] = {

                "id": "old-" + rec["id"], "question": "审批任务",

                "resume": False, "status": "needs_approval",

                "current_step": "", "phase": "",

                "report": {"approval_id": rec["id"]},

                "error": "", "created_at": time.time(),

            }

        code, d = self._post("/approvals/" + rec["id"] + "/approve", {})

        self.assertEqual(code, 200)

        self.assertTrue(d["resumed_job_id"])

        last = None

        for _ in range(50):

            time.sleep(0.1)

            _code, jd = self._get("/jobs/" + d["resumed_job_id"])

            last = jd["job"]

            if last["status"] in ("done", "error"):

                break

        self.assertEqual(last["status"], "done")



    def test_async_job(self):

        code, d = self._post("/jobs", {"question": "异步任务"})

        self.assertIn(code, (200, 202))

        self.assertTrue(d["ok"])

        jid = d["job_id"]

        last = None

        for _ in range(50):

            time.sleep(0.1)

            code, jd = self._get("/jobs/" + jid)

            self.assertEqual(code, 200)

            last = jd["job"]

            if last["status"] in ("done", "error"):

                break

        self.assertEqual(last["status"], "done")

        self.assertEqual(last["report"]["status"], "done")



    def test_health_and_run(self):

        code, d = self._get("/health")

        self.assertEqual(code, 200)

        self.assertTrue(d["ok"])

        code, d = self._post("/run", {"question": "服务测试"})

        self.assertEqual(code, 200)

        self.assertTrue(d["ok"])

        self.assertEqual(d["report"]["status"], "done")

        code, d = self._get("/report")

        self.assertEqual(code, 200)

        self.assertTrue(d["report"]["run_id"])

