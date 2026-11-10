# -*- coding: utf-8 -*-
"""V1 式团队状态机：目标路线 / 子路线 / 父帧 / 子帧 / skip / jump / stop。"""
from __future__ import annotations

import time
from dataclasses import dataclass, field


@dataclass
class RouteFrame:
    fid: str
    parent_id: str
    route: list
    kind: str = "root"
    why: str = ""
    queue: list = field(default_factory=list)

    def __post_init__(self):
        if not self.queue:
            self.queue = list(self.route)

    def snapshot(self) -> dict:
        return {"id": self.fid, "parent_id": self.parent_id,
                "route": list(self.route), "queue": list(self.queue),
                "kind": self.kind, "why": self.why}


class TeamStateMachine:
    PHASES = ("0", "1", "both", "all")

    def __init__(self, route=None, policy: str = "dialectic",
                 target_route=None, subroutes=None):
        self.target_route = [str(x) for x in (target_route or route or self.PHASES)]
        self.route = [str(x) for x in (route or self.target_route)]
        self.policy = str(policy or "dialectic")
        self.subroutes = subroutes
        self.frames = [RouteFrame("frame-0", "", self.target_route, "root")]
        self._frame_seq = 0
        self.executed = []
        self.pending_jump = ""
        self.current_subroute = ""
        self.frame_history = []
        self.trace = []
        self.stop_reason = ""
        self.state = {
            "unknown_n": 0, "candidates": 0, "answers": 0,
            "threads": 0, "actions": 0,
            "tension_seen": False, "decision_goal": False,
        }

    @property
    def current_frame(self) -> RouteFrame:
        return self.frames[-1]

    @property
    def parent_frame(self):
        return self.frames[-2] if len(self.frames) > 1 else None

    def _log(self, action: str, phase: str = "", why: str = "", **kw):
        row = {"ts": time.time(), "action": action,
               "phase": phase, "why": why, "frame": self.current_frame.fid}
        row.update(kw)
        self.trace.append(row)

    def push_subroute(self, route, why: str = "", kind: str = "subroute") -> str:
        route = [str(x) for x in (route or [])]
        if not route:
            return ""
        self._frame_seq += 1
        fid = "frame-" + str(self._frame_seq)
        parent = self.current_frame
        child = RouteFrame(fid, parent.fid, route, kind, why)
        self.frames.append(child)
        self.frame_history.append({"action": "enter", "frame": child.snapshot(),
                                   "parent": parent.fid, "why": why})
        self.current_subroute = fid
        self._log("frame_enter", why=why, child=fid, parent=parent.fid,
                  route=route)
        return fid

    def pop_subroute(self, why: str = "") -> bool:
        if len(self.frames) <= 1:
            return False
        child = self.frames.pop()
        self.frame_history.append({"action": "exit", "frame": child.snapshot(),
                                   "parent": self.current_frame.fid, "why": why})
        self.current_subroute = (self.frames[-1].fid
                                 if len(self.frames) > 1 else "")
        self._log("frame_exit", why=why, child=child.fid,
                  parent=self.current_frame.fid)
        return True

    def begin_round(self) -> None:
        """开始新一轮：重置路线队列/帧栈，保留层信号与 trace。"""
        self.frames = [RouteFrame("frame-0", "", self.target_route, "root")]
        self._frame_seq = 0
        self.executed = []
        self.current_subroute = ""
        self.pending_jump = ""
        self.stop_reason = ""
        self._log("round_begin", why="spiral_round")

    def before(self, phase: str) -> dict:
        phase = str(phase)
        if self.policy == "autonomous":
            self._log("run", phase, "autonomous_policy")
            return {"action": "run", "why": "autonomous_policy"}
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

        for key, src in (("unknown_n", "suspensions"),
                         ("candidates", "candidates"),
                         ("answers", "answers"),
                         ("threads", "threads"),
                         ("actions", "actions")):
            self.state[key] = max(int(self.state.get(key) or 0), _n(src))
        if self.state["threads"] or data.get("tension"):
            self.state["tension_seen"] = True
        if data.get("decision"):
            self.state["decision_goal"] = True
        if phase not in self.executed:
            self.executed.append(phase)
        self._log("executed", phase, "ok" if getattr(result, "ok", False) else "fail")
        if phase in ("both", "all") and self.state.get("unknown_n")                 and "0" in self.target_route:
            if self.pending_jump != "0":
                self.pending_jump = "0"
                self._log("jump", "0", "仍有未定/悬置，回跳 0")
        if getattr(result, "stop", False):
            self.stop_reason = "executor_stop"
            self._log("stop", phase, "executor_stop")
        if isinstance(data.get("subroute"), (list, tuple)) and data.get("subroute"):
            self.push_subroute(data["subroute"], str(data.get("subroute_why") or ""))
        if bool(data.get("exit_subroute")):
            self.pop_subroute("executor_exit_subroute")

    def next_phase(self) -> str:
        if self.stop_reason:
            return ""
        if self.pending_jump:
            p = self.pending_jump
            self.pending_jump = ""
            if p == "0":
                return p
        while self.frames:
            frame = self.current_frame
            while frame.queue:
                p = frame.queue.pop(0)
                if p not in self.executed or p == "0":
                    return p
            if len(self.frames) > 1:
                self.pop_subroute("subroute_done")
                continue
            break
        return ""

    @classmethod
    def from_snapshot(cls, snap: dict):
        obj = cls.__new__(cls)
        obj.target_route = list(snap.get("target_route") or [])
        obj.route = list(obj.target_route)
        obj.policy = str(snap.get("policy") or "dialectic")
        obj.subroutes = None
        obj.frames = []
        for fr in (snap.get("frames") or []):
            obj.frames.append(RouteFrame(
                fid=str(fr.get("id") or ""),
                parent_id=str(fr.get("parent_id") or ""),
                route=list(fr.get("route") or []),
                kind=str(fr.get("kind") or "root"),
                why=str(fr.get("why") or ""),
                queue=list(fr.get("queue") or []),
            ))
        if not obj.frames:
            obj.frames = [RouteFrame("frame-0", "", obj.target_route, "root")]
        _seq = 0
        for f in obj.frames:
            try:
                _seq = max(_seq, int(str(f.fid).split("-")[-1]))
            except Exception:  # noqa: BLE001
                pass
        obj._frame_seq = _seq
        obj.executed = list(snap.get("executed") or [])
        obj.pending_jump = str(snap.get("pending_jump") or "")
        obj.current_subroute = str(snap.get("current_subroute") or "")
        obj.frame_history = list(snap.get("frame_history") or [])
        obj.trace = list(snap.get("trace") or [])
        obj.stop_reason = str(snap.get("stop_reason") or "")
        obj.state = dict(snap.get("state") or {})
        return obj

    def snapshot(self) -> dict:
        return {"schema": "meta_dgtf_agent.team_state_machine.v1",
                "policy": self.policy,
                "target_route": list(self.target_route),
                "executed": list(self.executed),
                "current_subroute": self.current_subroute,
                "current_frame": self.current_frame.snapshot(),
                "frame_history": list(self.frame_history),
                "parent_frame": (self.parent_frame.snapshot()
                                 if self.parent_frame else None),
                "frames": [f.snapshot() for f in self.frames],
                "state": dict(self.state),
                "pending_jump": self.pending_jump,
                "stop_reason": self.stop_reason,
                "trace": list(self.trace)}
