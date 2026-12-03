# -*- coding: utf-8 -*-
"""Four-layer execution core extracted from the old team/team_state chain.

Self-contained: types, four-phase plan, route/frame state machine,
checkpoint/resume, budget/stop, and output synthesis.  The old team.py /
team_state.py / contracts.py / state.py / scheduler.py / composer.py /
synthesis.py can be deleted after this module is wired in.
"""
from __future__ import annotations

import json
import time
from dataclasses import asdict, dataclass, field
from enum import Enum
from pathlib import Path


class Phase(str, Enum):
    OBSERVE = "0"
    RESEARCH = "1"
    DEBATE = "both"
    INTEGRATE = "all"


class AgentStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    PAUSED = "paused"
    DONE = "done"
    FAILED = "failed"
    BLOCKED = "blocked"


@dataclass
class AgentGoal:
    question: str
    answer_contract: dict = field(default_factory=dict)
    mode: str = "agent"
    max_steps: int = 8


@dataclass
class AgentStep:
    step_id: str
    phase: Phase
    title: str
    instruction: str
    carry: list[str] = field(default_factory=list)


@dataclass
class StepResult:
    step_id: str
    ok: bool
    summary: str = ""
    evidence: list[dict] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    carry: list[str] = field(default_factory=list)
    stop: bool = False
    data: dict = field(default_factory=dict)
    tokens: int = 0


@dataclass
class AgentState:
    run_id: str
    goal: AgentGoal
    status: AgentStatus = AgentStatus.PENDING
    current_index: int = 0
    steps: list[AgentStep] = field(default_factory=list)
    outcomes: list[StepResult] = field(default_factory=list)
    carry: list[str] = field(default_factory=list)
    calls: int = 0
    tokens: int = 0
    started_at: float = field(default_factory=time.time)
    updated_at: float = field(default_factory=time.time)
    stop_reason: str = ""
    error: str = ""

    def __post_init__(self) -> None:
        if not self.run_id:
            self.run_id = "agent-" + str(int(time.time() * 1000))

    def touch(self) -> None:
        self.updated_at = time.time()

    def to_dict(self) -> dict:
        d = asdict(self)
        d["status"] = self.status.value
        d["steps"] = [asdict(s) | {"phase": s.phase.value} for s in self.steps]
        d["outcomes"] = [asdict(o) for o in self.outcomes]
        d["goal"] = asdict(self.goal)
        return d

    @classmethod
    def from_dict(cls, d: dict) -> "AgentState":
        goal = AgentGoal(**dict(d.get("goal") or {}))
        steps = [
            AgentStep(step_id=s["step_id"], phase=Phase(s["phase"]),
                      title=s.get("title", ""), instruction=s.get("instruction", ""),
                      carry=list(s.get("carry") or []))
            for s in (d.get("steps") or [])
        ]
        outcomes = [StepResult(**dict(o)) for o in (d.get("outcomes") or [])]
        st = cls(run_id=str(d.get("run_id") or ""), goal=goal,
                 status=AgentStatus(str(d.get("status") or "pending")),
                 current_index=int(d.get("current_index") or 0),
                 steps=steps, outcomes=outcomes,
                 carry=list(d.get("carry") or []),
                 calls=int(d.get("calls") or 0), tokens=int(d.get("tokens") or 0),
                 started_at=float(d.get("started_at") or time.time()),
                 updated_at=float(d.get("updated_at") or time.time()),
                 stop_reason=str(d.get("stop_reason") or ""),
                 error=str(d.get("error") or ""))
        return st

    def save(self, path: str | Path) -> None:
        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(self.to_dict(), ensure_ascii=False, indent=2),
                     encoding="utf-8")

    @classmethod
    def load(cls, path: str | Path) -> "AgentState":
        return cls.from_dict(json.loads(Path(path).read_text(encoding="utf-8")))


@dataclass
class AgentPlan:
    goal: AgentGoal
    steps: list[AgentStep] = field(default_factory=list)
    stop_reason: str = "stages_done"

    @classmethod
    def four_phase(cls, goal: AgentGoal) -> "AgentPlan":
        """默认认知骨架：观察 → 研究 → 对撞 → 整合。"""
        q = goal.question
        steps = [
            AgentStep("0", Phase.OBSERVE, "观察与展开",
                      "拆出问题中的对象、边界、未定项与可能的线头。"),
            AgentStep("1", Phase.RESEARCH, "研究与取证",
                      "为上述对象/边界找证据，形成可核对的答案候选。"),
            AgentStep("both", Phase.DEBATE, "对撞与裁决",
                      "把候选放到对立位置，保留败方、标出未裁决项。"),
            AgentStep("all", Phase.INTEGRATE, "整合与行动",
                      "收束为结论/行动/未决清单；不得强行闭合。"),
        ]
        for s in steps:
            s.instruction = s.instruction + "\n问题：" + q
        return cls(goal=goal, steps=steps)



def _compose_report(state: "AgentState") -> dict:
    last = state.outcomes[-1] if state.outcomes else None
    evidence = []
    for o in state.outcomes:
        evidence.extend(o.evidence or [])
    steps = []
    for o in state.outcomes:
        steps.append({"step_id": o.step_id, "ok": o.ok,
                      "summary": o.summary, "errors": o.errors})
    return {
        "schema": "meta_dgtf_agent.report.v1",
        "run_id": state.run_id,
        "goal": state.goal.question,
        "status": state.status.value,
        "answer": (last.summary if last else ""),
        "stop_reason": state.stop_reason,
        "approval_id": str((((last.data or {}) if last else {}).get("approval_id")) or ""),
        "steps": steps,
        "evidence": evidence[:40],
        "unresolved_carry": list(state.carry or []),
    }


class OutputComposer:
    def compose(self, state: AgentState) -> dict:
        last = state.outcomes[-1] if state.outcomes else None
        evidence = []
        for o in state.outcomes:
            evidence.extend(o.evidence or [])
        steps = []
        for o in state.outcomes:
            steps.append({"step_id": o.step_id, "ok": o.ok,
                          "summary": o.summary, "errors": o.errors})
        return {
            "schema": "meta_dgtf_agent.report.v1",
            "run_id": state.run_id,
            "goal": state.goal.question,
            "status": state.status.value,
            "answer": (last.summary if last else ""),
            "stop_reason": state.stop_reason,
            "approval_id": str((((last.data or {}) if last else {}).get("approval_id")) or ""),
            "steps": steps,
            "evidence": evidence[:40],
            "unresolved_carry": list(state.carry or []),
        }

    def render_markdown(self, state: AgentState) -> str:
        d = self.compose(state)
        lines = ["# Meta-DGTF-Agent 报告", "", "## 目标", d["goal"], "",
                 "## 状态", "%s · 停止原因：%s" % (d["status"], d["stop_reason"]),
                 "", "## 收束答案", d["answer"] or "（无收束答案）", "",
                 "## 过程"]
        for s in d["steps"]:
            lines.append("- [%s] %s %s" % (
                s["step_id"], "OK" if s["ok"] else "FAIL", s["summary"][:200]))
        lines += ["", "## 未决 / carry"]
        if d["unresolved_carry"]:
            for c in d["unresolved_carry"]:
                lines.append("- " + c)
        else:
            lines.append("- 无")
        lines += ["", "## 证据数", str(len(d["evidence"]))]
        return "\n".join(lines) + "\n"

    def render_json(self, state: AgentState) -> str:
        return json.dumps(self.compose(state), ensure_ascii=False, indent=2)


class TeamSynthesizer:
    PRIORITY = ("all", "both", "1", "0")

    def synthesize(self, result: dict) -> dict:
        result = dict(result or {})
        phases = dict(result.get("phases") or result.get("phase_results") or {})
        sm = dict(result.get("state_machine") or {})
        total = dict(result.get("total") or {})
        if not phases:
            for s in (total.get("steps") or []):
                sid = str(s.get("step_id") or "")
                if sid:
                    phases[sid] = {"summary": s.get("summary") or "",
                                   "ok": bool(s.get("ok"))}
        executed = list(sm.get("executed") or [])
        order = list(result.get("chain_order") or executed)

        answer = ""
        answer_from = ""
        for p in self.PRIORITY:
            rep = phases.get(p) or {}
            txt = str(rep.get("summary") or rep.get("answer") or "").strip()
            if txt:
                answer, answer_from = txt, p
                break
        if not answer:
            answer = str(total.get("answer") or "")

        evidence = []
        unresolved = []
        for p, rep in phases.items():
            for ev in (rep.get("evidence") or []):
                evidence.append({"phase": p, "evidence": ev})
            for c in (rep.get("carry") or []):
                unresolved.append({"phase": p, "carry": c})
        skipped = [p for p in ("0", "1", "both", "all")
                   if p not in executed
                   and p not in (order or [])]
        return {
            "schema": "meta_dgtf_agent.team_synthesis.v1",
            "answer": answer,
            "answer_from": answer_from,
            "chain_order": order,
            "executed": executed,
            "skipped": skipped,
            "evidence": evidence[:40],
            "unresolved": unresolved[:40],
            "status": total.get("status"),
            "stop_reason": total.get("stop_reason") or sm.get("stop_reason"),
            "signals": dict(sm.get("state") or {}),
        }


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


class StatefulChainTeam:
    """总 Agent：V1 式状态机顺序跑多轮 0/1/both/all，可 checkpoint/resume。"""

    def __init__(self, phase_executors: dict, route=None, max_steps: int = 16,
                 target_route=None, subroutes=None, checkpoint_path=None,
                 max_wall_seconds: float = 0.0, max_tokens: int = 0,
                 rounds: int = 1, on_step=None, policy: str = "dialectic",
                 auto_rounds: bool = False):
        self.phase_executors = dict(phase_executors or {})
        self.route = list(route or ("0", "1", "both", "all"))
        self.target_route = list(target_route or self.route)
        self.subroutes = subroutes
        self.max_steps = max(1, int(max_steps or 16))
        self.max_wall_seconds = max(0.0, float(max_wall_seconds or 0))
        self.max_tokens = max(0, int(max_tokens or 0))
        self.rounds = max(1, int(rounds or 1))
        self.auto_rounds = bool(auto_rounds)
        self.on_step = on_step
        self.policy = str(policy or "dialectic")
        from pathlib import Path
        self.checkpoint_path = Path(checkpoint_path) if checkpoint_path else None

    def _save(self, question, state, sm, round_index):
        if not self.checkpoint_path:
            return
        import json
        p = self.checkpoint_path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps({
            "schema": "meta_dgtf_agent.stateful_chain_ckpt.v1",
            "question": question,
            "round_index": int(round_index),
            "rounds": int(self.rounds),
            "state": state.to_dict(),
            "state_machine": sm.snapshot(),
        }, ensure_ascii=False, indent=2), encoding="utf-8")

    def _load(self):
        import json
        if not self.checkpoint_path or not self.checkpoint_path.is_file():
            return None
        return json.loads(self.checkpoint_path.read_text(encoding="utf-8"))

    def run(self, question: str, resume: bool = False, on_step=None) -> dict:
        import time as _time

        _t0 = _time.time()
        loaded = self._load() if resume else None
        round_index = 0
        if loaded:
            question = str(loaded.get("question") or question)
            round_index = int(loaded.get("round_index") or 0)
            sm = TeamStateMachine.from_snapshot(loaded.get("state_machine") or {})
            state = AgentState.from_dict(loaded.get("state") or {})
            state.status = AgentStatus.RUNNING
            state.stop_reason = ""
        else:
            goal = AgentGoal(question=str(question))
            full = AgentPlan.four_phase(goal)
            sm = TeamStateMachine(self.route, target_route=self.target_route,
                                  subroutes=self.subroutes, policy=self.policy)
            state = AgentState(run_id="", goal=goal, steps=list(full.steps))
            state.status = AgentStatus.RUNNING
        steps = {str(s.step_id): s for s in (state.steps or [])}
        if not steps:
            full = AgentPlan.four_phase(state.goal)
            state.steps = list(full.steps)
            steps = {str(s.step_id): s for s in state.steps}
        order = []
        self._last_round_index = round_index
        while round_index < self.rounds and state.status == AgentStatus.RUNNING:
            self._last_round_index = round_index
            exhausted = False
            for _ in range(self.max_steps):
                phase = sm.next_phase()
                if not phase:
                    break
                dec = sm.before(phase)
                if dec.get("action") == "skip":
                    self._save(question, state, sm, round_index)
                    continue
                step = steps.get(str(phase))
                if step is None:
                    sm.stop_reason = "unknown_phase:" + str(phase)
                    break
                ex = self.phase_executors.get(str(phase))
                if ex is None:
                    res = StepResult(step.step_id, False,
                                     errors=["no_phase_agent:" + str(phase)])
                else:
                    step.carry = list(state.carry or [])
                    order.append(str(phase))
                    _cb = on_step or self.on_step
                    if _cb:
                        try:
                            _cb("start", step, state)
                        except Exception:  # noqa: BLE001
                            pass
                    res = ex.execute(step, state)
                    if _cb:
                        try:
                            _cb("end", step, state, result=res)
                        except Exception:  # noqa: BLE001
                            pass
                sm.after(phase, res)
                state.outcomes.append(res)
                state.tokens += int(getattr(res, "tokens", 0) or 0)
                state.carry = list(getattr(res, "carry", None) or [])
                state.current_index = len(state.outcomes)
                self._save(question, state, sm, round_index)
                if self.max_tokens and state.tokens >= self.max_tokens:
                    state.status = AgentStatus.BLOCKED
                    state.stop_reason = "token_budget"
                    self._save(question, state, sm, round_index)
                    return self._result(question, order, state, sm)
                if self.max_wall_seconds and (_time.time() - _t0) >= self.max_wall_seconds:
                    state.status = AgentStatus.BLOCKED
                    state.stop_reason = "wall_timeout"
                    self._save(question, state, sm, round_index)
                    return self._result(question, order, state, sm)
                if bool((res.data or {}).get("requires_approval")):
                    state.status = AgentStatus.BLOCKED
                    state.stop_reason = "approval_required"
                    self._save(question, state, sm, round_index)
                    return self._result(question, order, state, sm)
                if getattr(res, "stop", False):
                    state.status = AgentStatus.DONE if res.ok else AgentStatus.FAILED
                    state.stop_reason = "executor_stop"
                    self._save(question, state, sm, round_index)
                    return self._result(question, order, state, sm)
            else:
                exhausted = True
            if self.auto_rounds and state.status == AgentStatus.RUNNING:
                _ok = bool(state.outcomes) and all(
                    bool(getattr(x, "ok", False)) for x in state.outcomes)
                if _ok:
                    state.status = AgentStatus.DONE
                    state.stop_reason = "target_complete"
                    self._save(question, state, sm, round_index)
                    break
            pending = bool(sm.pending_jump or len(sm.frames) > 1
                           or any(f.queue for f in sm.frames))
            if exhausted and pending:
                state.status = AgentStatus.BLOCKED
                state.stop_reason = "max_steps"
                self._save(question, state, sm, round_index)
                break
            round_index += 1
            if round_index >= self.rounds:
                state.status = AgentStatus.DONE
                state.stop_reason = "rounds_done"
                break
            sm.begin_round()
            self._save(question, state, sm, round_index)
        if state.status == AgentStatus.RUNNING:
            state.status = AgentStatus.DONE
            state.stop_reason = sm.stop_reason or "state_machine_done"
        self._save(question, state, sm, round_index)
        return self._result(question, order, state, sm)

    def _result(self, question, order, state, sm):
        report = _compose_report(state)
        result = {
            "schema": "meta_dgtf_agent.stateful_chain.v1",
            "question": question,
            "rounds": int(getattr(self, "rounds", 1) or 1),
            "round_index": int(getattr(self, "_last_round_index", 0) or 0),
            "chain_order": order,
            "total": report,
            "state_machine": sm.snapshot(),
        }
        try:
                result["synthesis"] = TeamSynthesizer().synthesize(result)
        except Exception:  # noqa: BLE001
            result["synthesis"] = {}
        return result