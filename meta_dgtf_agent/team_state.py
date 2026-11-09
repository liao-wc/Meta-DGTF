# -*- coding: utf-8 -*-
"""V1 式团队状态机：层顺序 / skip / jump / stop / trace。"""
from __future__ import annotations

import time


class TeamStateMachine:
    PHASES = ("0", "1", "both", "all")

    def __init__(self, route=None, policy: str = "dialectic"):
        self.route = [str(x) for x in (route or self.PHASES)]
        self.policy = str(policy or "dialectic")
        self.queue = list(self.route)
        self.executed = []
        self.pending_jump = ""
        self.trace = []
        self.stop_reason = ""
        self.state = {
            "unknown_n": 0,
            "candidates": 0,
            "answers": 0,
            "threads": 0,
            "actions": 0,
            "tension_seen": False,
            "decision_goal": False,
        }

    def _log(self, action: str, phase: str = "", why: str = ""):
        self.trace.append({"ts": time.time(), "action": action,
                           "phase": phase, "why": why})

    def before(self, phase: str) -> dict:
        phase = str(phase)
        if phase == "both" and not self.state.get("tension_seen")                 and not self.state.get("decision_goal"):
            why = "无张力信号，状态机跳过 both"
            self._log("skip", phase, why)
            return {"action": "skip", "why": why}
        if phase == "all" and not self.state.get("threads")                 and not self.state.get("decision_goal"):
            why = "无对撞/决策信号，状态机跳过 all"
            self._log("skip", phase, why)
            return {"action": "skip", "why": why}
        self._log("run", phase, "允许执行")
        return {"action": "run", "why": "允许执行"}

    def after(self, phase: str, result) -> None:
        phase = str(phase)
        data = dict(getattr(result, "data", None) or {})
        def _n(key):
            v = data.get(key)
            return len(v) if isinstance(v, list) else int(v or 0)
        self.state["unknown_n"] = max(
            int(self.state.get("unknown_n") or 0), _n("suspensions"))
        self.state["candidates"] = max(
            int(self.state.get("candidates") or 0), _n("candidates"))
        self.state["answers"] = max(
            int(self.state.get("answers") or 0), _n("answers"))
        self.state["threads"] = max(
            int(self.state.get("threads") or 0), _n("threads"))
        self.state["actions"] = max(
            int(self.state.get("actions") or 0), _n("actions"))
        if self.state["threads"] or data.get("tension"):
            self.state["tension_seen"] = True
        if data.get("decision"):
            self.state["decision_goal"] = True
        if phase not in self.executed:
            self.executed.append(phase)
        self._log("executed", phase, "ok" if getattr(result, "ok", False) else "fail")
        if phase in ("both", "all") and self.state.get("unknown_n") and "0" in self.route:
            if self.pending_jump != "0":
                self.pending_jump = "0"
                self._log("jump", "0", "仍有未定/悬置，回跳 0")
        if getattr(result, "stop", False):
            self.stop_reason = "executor_stop"
            self._log("stop", phase, "executor_stop")

    def next_phase(self) -> str:
        if self.stop_reason:
            return ""
        if self.pending_jump:
            p = self.pending_jump
            self.pending_jump = ""
            if p not in self.executed or p == "0":
                return p
        while self.queue:
            p = self.queue.pop(0)
            if p not in self.executed or p == "0":
                return p
        return ""

    def snapshot(self) -> dict:
        return {"schema": "meta_dgtf_agent.team_state_machine.v1",
                "policy": self.policy, "route": list(self.route),
                "executed": list(self.executed), "state": dict(self.state),
                "stop_reason": self.stop_reason, "trace": list(self.trace)}
