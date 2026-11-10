# -*- coding: utf-8 -*-
"""Agent HTTP 服务：App/DSH 的最小 JSON 入口。"""
from __future__ import annotations

import json
import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from .approvals import ApprovalStore
from .jobs import AgentJobManager
from .service import AgentService
from .team_jobs import TeamJobManager
from .version import VERSION
WEB_INDEX = Path(__file__).resolve().parent / "web" / "index.html"


class AgentHTTPServer(ThreadingHTTPServer):
    def __init__(self, addr, executor, state_dir=".agent_state",
                 plan_factory=None, budget=None, team_runner=None):
        self.executor = executor
        self.team_runner = team_runner
        self.state_dir = Path(state_dir)
        self.state_dir.mkdir(parents=True, exist_ok=True)
        self.plan_factory = plan_factory
        self.budget = budget
        self.service = AgentService(executor, plan_factory=plan_factory,
                                    state_dir=self.state_dir,
                                    budget=budget)
        self.jobs = AgentJobManager(self.service)
        self.team_jobs = TeamJobManager(team_runner) if team_runner else None
        self.approvals = ApprovalStore()
        self.lock = threading.Lock()
        super().__init__(addr, AgentRequestHandler)


class AgentRequestHandler(BaseHTTPRequestHandler):
    server_version = "MetaDGTFAgent/" + VERSION

    def log_message(self, fmt, *args):
        return  # 静默；由调用方决定日志

    def _json(self, obj, status=200):
        data = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _auth(self) -> bool:
        expected = os.getenv("DGTF_AGENT_TOKEN", "").strip()
        if not expected:
            return True
        got = (self.headers.get("X-Agent-Token") or "").strip()
        if not got:
            q = parse_qs(urlparse(self.path).query)
            got = (q.get("t") or [""])[0]
        return got == expected

    def do_GET(self):
        if not self._auth():
            return self._json({"ok": False, "error": "unauthorized"}, 401)
        p = urlparse(self.path).path
        if p in ("/", "/index.html"):
            try:
                html = WEB_INDEX.read_text(encoding="utf-8")
            except OSError:
                return self._json({"ok": False, "error": "web_missing"}, 500)
            data = html.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return
        if p == "/health":
            return self._json({"ok": True, "version": VERSION,
                               "service": "Meta-DGTF-Agent"})
        if p == "/report":
            rp = self.server.state_dir / "report.json"
            if not rp.is_file():
                return self._json({"ok": False, "error": "no_report"}, 404)
            return self._json({"ok": True,
                               "report": json.loads(rp.read_text(encoding="utf-8"))})
        if p == "/team/jobs":
            if self.server.team_jobs is None:
                return self._json({"ok": False, "error": "team_not_configured"}, 501)
            return self._json({"ok": True, "jobs": self.server.team_jobs.list()})
        if p.startswith("/team/jobs/"):
            if self.server.team_jobs is None:
                return self._json({"ok": False, "error": "team_not_configured"}, 501)
            job = self.server.team_jobs.get(p[len("/team/jobs/"):])
            if not job:
                return self._json({"ok": False, "error": "team_job_not_found"}, 404)
            return self._json({"ok": True, "job": job})
        if p == "/approvals":
            q = parse_qs(urlparse(self.path).query)
            status = (q.get("status") or [""])[0]
            return self._json({"ok": True,
                               "approvals": self.server.approvals.list(status)})
        if p.startswith("/approvals/"):
            rec = self.server.approvals.get(p[len("/approvals/"):])
            if not rec:
                return self._json({"ok": False, "error": "approval_not_found"}, 404)
            return self._json({"ok": True, "approval": rec})
        if p == "/jobs":
            return self._json({"ok": True, "jobs": self.server.jobs.list()})
        if p.startswith("/jobs/"):
            job = self.server.jobs.get(p[len("/jobs/"):])
            if not job:
                return self._json({"ok": False, "error": "job_not_found"}, 404)
            return self._json({"ok": True, "job": job})
        return self._json({"ok": False, "error": "not_found"}, 404)

    def do_POST(self):
        if not self._auth():
            return self._json({"ok": False, "error": "unauthorized"}, 401)
        p = urlparse(self.path).path
        if p == "/team/jobs":
            if self.server.team_jobs is None:
                return self._json({"ok": False, "error": "team_not_configured"}, 501)
            try:
                n = int(self.headers.get("Content-Length") or 0)
                body = json.loads(self.rfile.read(n).decode("utf-8", "replace") or "{}")
            except Exception as exc:  # noqa: BLE001
                return self._json({"ok": False, "error": "bad_json:" + str(exc)}, 400)
            question = str(body.get("question") or "").strip()
            if not question:
                return self._json({"ok": False, "error": "question_required"}, 400)
            jid = self.server.team_jobs.submit(question,
                                               resume=bool(body.get("resume")))
            return self._json({"ok": True, "job_id": jid}, 202)
        if p == "/team/run":
            if self.server.team_runner is None:
                return self._json({"ok": False, "error": "team_not_configured"}, 501)
            try:
                n = int(self.headers.get("Content-Length") or 0)
                body = json.loads(self.rfile.read(n).decode("utf-8", "replace") or "{}")
            except Exception as exc:  # noqa: BLE001
                return self._json({"ok": False, "error": "bad_json:" + str(exc)}, 400)
            question = str(body.get("question") or "").strip()
            if not question:
                return self._json({"ok": False, "error": "question_required"}, 400)
            try:
                with self.server.lock:
                    team = self.server.team_runner.run(
                        question, resume=bool(body.get("resume")))
                return self._json({"ok": True, "team": team})
            except Exception as exc:  # noqa: BLE001
                return self._json({"ok": False,
                                   "error": "%s: %s" % (type(exc).__name__, exc)}, 500)
        if p.startswith("/approvals/") and (p.endswith("/approve")
                                           or p.endswith("/reject")):
            try:
                n = int(self.headers.get("Content-Length") or 0)
                body = json.loads(self.rfile.read(n).decode("utf-8", "replace") or "{}")
            except Exception:
                body = {}
            _parts = p.split("/")
            rid = _parts[2] if len(_parts) > 2 else ""
            rec = self.server.approvals.decide(
                rid, approve=p.endswith("/approve"),
                note=str(body.get("note") or ""))
            if not rec:
                return self._json({"ok": False, "error": "approval_not_found"}, 404)
            resumed = ""
            resumed_team = ""
            if rec.get("status") == "approved":
                resumed = self.server.jobs.resume_for_approval(rec.get("id"))
                if self.server.team_jobs is not None:
                    resumed_team = self.server.team_jobs.resume_for_approval(
                        rec.get("id"))
            return self._json({"ok": True, "approval": rec,
                               "resumed_job_id": resumed,
                               "resumed_team_job_id": resumed_team})
        if p not in ("/run", "/resume", "/jobs"):
            return self._json({"ok": False, "error": "not_found"}, 404)
        try:
            n = int(self.headers.get("Content-Length") or 0)
            body = json.loads(self.rfile.read(n).decode("utf-8", "replace") or "{}")
        except Exception as exc:  # noqa: BLE001
            return self._json({"ok": False, "error": "bad_json:" + str(exc)}, 400)
        question = str(body.get("question") or "").strip()
        if not question:
            return self._json({"ok": False, "error": "question_required"}, 400)
        resume = (p == "/resume") or bool(body.get("resume"))
        if p == "/jobs":
            jid = self.server.jobs.submit(question, resume=resume)
            return self._json({"ok": True, "job_id": jid}, 202)
        try:
            with self.server.lock:
                report = self.server.service.run(question, resume=resume)
            return self._json({"ok": True, "report": report})
        except Exception as exc:  # noqa: BLE001
            return self._json({"ok": False,
                               "error": "%s: %s" % (type(exc).__name__, exc)}, 500)
