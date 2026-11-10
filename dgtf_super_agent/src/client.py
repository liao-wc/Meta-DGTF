# -*- coding: utf-8 -*-
"""Agent HTTP 客户端：DSH/App 的最小调用面。"""
from __future__ import annotations

import json
import time
import urllib.request
from urllib.parse import quote


class AgentClient:
    def __init__(self, base_url: str = "http://127.0.0.1:8790", token: str = "",
                 timeout: float = 180.0):
        self.base_url = base_url.rstrip("/")
        self.token = token.strip()
        self.timeout = float(timeout)

    def _url(self, path: str) -> str:
        if not self.token:
            return self.base_url + path
        sep = "&" if "?" in path else "?"
        return self.base_url + path + sep + "t=" + quote(self.token)

    def _request(self, method: str, path: str, body=None):
        data = (json.dumps(body, ensure_ascii=False).encode("utf-8")
                if body is not None else None)
        headers = {"Content-Type": "application/json"}
        if self.token:
            headers["X-Agent-Token"] = self.token
        req = urllib.request.Request(self._url(path), data=data,
                                     headers=headers, method=method)
        with urllib.request.urlopen(req, timeout=self.timeout) as resp:
            raw = resp.read().decode("utf-8", "replace")
        return json.loads(raw) if raw.strip() else {}

    def health(self) -> dict:
        return self._request("GET", "/health")

    def submit_job(self, question: str, resume: bool = False) -> str:
        d = self._request("POST", "/jobs", {"question": str(question),
                                            "resume": bool(resume)})
        if not d.get("ok"):
            raise RuntimeError("submit_failed: " + str(d.get("error") or d))
        return str(d.get("job_id") or "")

    def get_job(self, job_id: str) -> dict:
        d = self._request("GET", "/jobs/" + quote(job_id))
        if not d.get("ok"):
            raise RuntimeError("job_get_failed: " + str(d.get("error") or d))
        return dict(d.get("job") or {})

    def wait_job(self, job_id: str, interval: float = 0.7,
                 timeout: float = 600.0) -> dict:
        deadline = time.time() + float(timeout)
        while time.time() < deadline:
            job = self.get_job(job_id)
            if job.get("status") in ("done", "error"):
                return job
            time.sleep(float(interval))
        raise TimeoutError("job timeout: " + str(job_id))

    def run(self, question: str, resume: bool = False) -> dict:
        return self.wait_job(self.submit_job(question, resume=resume))

    def report(self, job: dict) -> dict:
        return dict((job or {}).get("report") or {})

    def approvals(self, status: str = "pending") -> list:
        d = self._request("GET", "/approvals?status=" + quote(status))
        return list(d.get("approvals") or [])

    def decide(self, approval_id: str, approve: bool, note: str = "") -> dict:
        d = self._request("POST", "/approvals/" + quote(approval_id) +
                          ("/approve" if approve else "/reject"),
                          {"note": note})
        if not d.get("ok"):
            raise RuntimeError("approval_failed: " + str(d.get("error") or d))
        return dict(d.get("approval") or {})
