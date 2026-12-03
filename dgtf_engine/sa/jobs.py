# -*- coding: utf-8 -*-
"""异步 Agent Job：给 Web/HTTP 提供 run 状态与当前步骤。"""
from __future__ import annotations

import threading
import time


class AgentJobManager:
    def __init__(self, service):
        self.service = service
        self.jobs = {}
        self.lock = threading.Lock()
        self.run_lock = threading.Lock()

    def _update(self, job_id, **kw):
        with self.lock:
            job = self.jobs.get(job_id)
            if job is not None:
                job.update(kw)

    def submit(self, question: str, resume: bool = False) -> str:
        job_id = "job-" + str(int(time.time() * 1000)) + "-" + str(len(self.jobs) + 1)
        with self.lock:
            self.jobs[job_id] = {"id": job_id, "question": question,
                                 "resume": bool(resume), "status": "queued",
                                 "current_step": "", "phase": "",
                                 "report": None, "error": "",
                                 "created_at": time.time()}
        th = threading.Thread(target=self._run, args=(job_id, question, resume),
                              daemon=True)
        th.start()
        return job_id

    def _run(self, job_id, question, resume):
        self._update(job_id, status="running")

        def cb(kind, step, state, **data):
            if kind == "start":
                self._update(job_id, status="running",
                             current_step=str(step.step_id),
                             phase=str(step.phase.value))
            elif kind == "end":
                self._update(job_id, current_step="", phase="")

        try:
            with self.run_lock:
                report = self.service.run(question, resume=resume,
                                          on_step=cb)
            _status = ("needs_approval"
                       if report.get("status") == "blocked" else "done")
            self._update(job_id, status=_status, report=report,
                         current_step="", phase="")
        except Exception as exc:  # noqa: BLE001
            self._update(job_id, status="error",
                         error="%s: %s" % (type(exc).__name__, exc),
                         current_step="", phase="")

    def resume_for_approval(self, approval_id: str):
        """审批通过后，自动把等待审批的 job 用 checkpoint 恢复。"""
        if not approval_id:
            return ""
        with self.lock:
            for job in self.jobs.values():
                report = job.get("report") or {}
                if (job.get("status") == "needs_approval"
                        and str(report.get("approval_id") or "") == str(approval_id)):
                    question = str(job.get("question") or "")
                    break
            else:
                return ""
        return self.submit(question, resume=True)

    def get(self, job_id):
        with self.lock:
            job = self.jobs.get(job_id)
            return dict(job) if job else None

    def list(self):
        with self.lock:
            return [dict(v) for v in self.jobs.values()]
