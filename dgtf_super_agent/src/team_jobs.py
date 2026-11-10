# -*- coding: utf-8 -*-
"""团队异步 Job：团队运行不阻塞 HTTP。"""
from __future__ import annotations

import threading
import time


class TeamJobManager:
    def __init__(self, team):
        self.team = team
        self.jobs = {}
        self.lock = threading.Lock()
        self.run_lock = threading.Lock()

    def _update(self, jid, **kw):
        with self.lock:
            if jid in self.jobs:
                self.jobs[jid].update(kw)

    def submit(self, question: str, resume: bool = False) -> str:
        jid = "team-" + str(int(time.time() * 1000)) + "-" + str(len(self.jobs) + 1)
        with self.lock:
            self.jobs[jid] = {"id": jid, "question": question,
                              "resume": bool(resume), "status": "queued",
                              "current_step": "", "phase": "",
                              "team": None, "error": "",
                              "created_at": time.time()}
        threading.Thread(target=self._run, args=(jid, question, resume),
                         daemon=True).start()
        return jid

    def _run(self, jid, question, resume):
        self._update(jid, status="running")

        def cb(kind, step, state, **data):
            if kind == "start":
                self._update(jid, current_step=str(step.step_id),
                             phase=str(getattr(step.phase, "value", step.phase)))
            elif kind == "end":
                self._update(jid, current_step="", phase="")

        try:
            with self.run_lock:
                try:
                    out = self.team.run(question, resume=resume, on_step=cb)
                except TypeError as exc:
                    if "on_step" not in str(exc):
                        raise
                    out = self.team.run(question, resume=resume)
            _tot = dict((out or {}).get("total") or {})
            _st = str(_tot.get("status") or "done")
            if _st == "blocked":
                if str(_tot.get("stop_reason") or "") == "approval_required":
                    _st = "needs_approval"
            self._update(jid, status=_st, team=out,
                         current_step="", phase="")
        except Exception as exc:  # noqa: BLE001
            self._update(jid, status="error",
                         error="%s: %s" % (type(exc).__name__, exc),
                         current_step="", phase="")

    def resume_for_approval(self, approval_id: str):
        """审批通过后，恢复因审批阻塞的团队 job。"""
        if not approval_id:
            return ""
        with self.lock:
            for job in self.jobs.values():
                team = job.get("team") or {}
                total = team.get("total") or {}
                if (job.get("status") == "needs_approval"
                        and str(total.get("approval_id") or "") == str(approval_id)):
                    question = str(job.get("question") or "")
                    break
            else:
                return ""
        return self.submit(question, resume=True)

    def get(self, jid):
        with self.lock:
            row = self.jobs.get(jid)
            return dict(row) if row else None

    def list(self):
        with self.lock:
            return [dict(x) for x in self.jobs.values()]
