# -*- coding: utf-8 -*-
"""多 Agent：四个层子 Agent + 一个总 Agent（总 Agent 也跑四层）。"""
from __future__ import annotations

import time
from concurrent.futures import ThreadPoolExecutor, as_completed

from .contracts import AgentGoal, Phase
from .scheduler import AgentPlan


def phase_plan(goal: AgentGoal, phase: str):
    """子 Agent 计划：只执行对应 0/1/both/all 一步。"""
    full = AgentPlan.four_phase(goal)
    want = str(phase)
    steps = [s for s in full.steps if str(s.phase.value) == want]
    if not steps:
        raise ValueError("unknown phase: " + want)
    return AgentPlan(goal=goal, steps=steps, stop_reason="phase_done")


class HierarchicalTeam:
    """四层子 Agent + 总 Agent。

    - phase_services：0 / 1 / both / all 各一个 AgentService
    - total_service：完整四阶段 AgentService（也执行 0/1/both/all）
    - run() 并行执行全部服务
    """

    PHASES = ("0", "1", "both", "all")

    def __init__(self, phase_services: dict, total_service,
                 max_workers: int = 5):
        missing = [p for p in self.PHASES if p not in (phase_services or {})]
        if missing:
            raise ValueError("missing phase services: " + ",".join(missing))
        self.phase_services = dict(phase_services)
        self.total_service = total_service
        self.max_workers = max(1, int(max_workers or 1))

    @classmethod
    def create(cls, phase_executors: dict, total_executor, state_dir,
               max_workers: int = 5):
        from .service import AgentService
        from pathlib import Path
        root = Path(state_dir)
        services = {}
        for phase, executor in phase_executors.items():
            services[phase] = AgentService(
                executor,
                plan_factory=(lambda g, p=phase: phase_plan(g, p)),
                state_dir=root / ("phase-" + phase),
            )
        total = AgentService(
            total_executor,
            state_dir=root / "total",
        )
        return cls(services, total, max_workers=max_workers)

    def run(self, question: str, resume: bool = False) -> dict:
        t0 = time.time()

        def _one(name, svc, **kw):
            try:
                return name, {"ok": True, "report": svc.run(question, **kw)}
            except Exception as exc:  # noqa: BLE001
                return name, {"ok": False,
                              "error": "%s: %s" % (type(exc).__name__, exc)}

        jobs = [("total", self.total_service)]
        jobs.extend((phase, self.phase_services[phase]) for phase in self.PHASES)
        results = {}
        with ThreadPoolExecutor(max_workers=self.max_workers) as pool:
            futs = [pool.submit(_one, name, svc) for name, svc in jobs]
            for fut in as_completed(futs):
                name, res = fut.result()
                results[name] = res
        total = (results.get("total") or {}).get("report") or {}
        phases = {p: (results.get(p) or {}).get("report") or {}
                  for p in self.PHASES}
        done = sum(1 for p in self.PHASES
                   if phases[p].get("status") == "done")
        return {
            "schema": "meta_dgtf_agent.hierarchical.v1",
            "question": question,
            "wall_s": round(time.time() - t0, 3),
            "total": total,
            "phases": phases,
            "phase_done": done,
            "phase_failed": len(self.PHASES) - done,
            "total_done": total.get("status") == "done",
            "total_steps": [s.get("step_id") for s in (total.get("steps") or [])],
        }

class AgentTeam:
    """同构 Agent 并行：每个 Agent 都跑完整计划。"""

    def __init__(self, agents, max_workers: int = 4):
        self.agents = list(agents or [])
        self.max_workers = max(1, int(max_workers or 1))

    def run(self, question: str, resume: bool = False) -> dict:
        t0 = time.time()
        results = {}

        def _one(name, svc):
            try:
                return name, {"ok": True, "report": svc.run(question, resume=resume)}
            except Exception as exc:  # noqa: BLE001
                return name, {"ok": False,
                              "error": "%s: %s" % (type(exc).__name__, exc)}

        with ThreadPoolExecutor(max_workers=self.max_workers) as pool:
            futs = [pool.submit(_one, name, svc) for name, svc in self.agents]
            for fut in as_completed(futs):
                name, res = fut.result()
                results[name] = res
        done = sum(1 for r in results.values()
                   if r.get("ok") and (r.get("report") or {}).get("status") == "done")
        return {
            "schema": "meta_dgtf_agent.team.v1",
            "question": question,
            "n": len(results),
            "done": done,
            "failed": len(results) - done,
            "wall_s": round(time.time() - t0, 3),
            "agents": results,
        }

class PhaseDelegatingExecutor:
    """总 Agent 的 StepExecutor：每一步交给对应的层子 Agent，保持 V1 式顺序。"""

    def __init__(self, phase_executors: dict):
        self.phase_executors = dict(phase_executors or {})
        self.phase_results = {}
        self.order = []

    def execute(self, step, state):
        ex = self.phase_executors.get(str(step.step_id))
        if ex is None:
            from .contracts import StepResult
            return StepResult(step_id=step.step_id, ok=False,
                              errors=["no_phase_agent:" + str(step.step_id)])
        self.order.append(step.step_id)
        res = ex.execute(step, state)
        self.phase_results[step.step_id] = res
        return res


class V1ChainTeam:
    """V1 主链式多 Agent：总 Agent 顺序跑 0/1/both/all，每层委托给子 Agent。"""

    def __init__(self, phase_executors: dict, state_dir=".agent_state/v1_chain"):
        self.phase_executors = dict(phase_executors or {})
        self.state_dir = state_dir
        self.chain = PhaseDelegatingExecutor(self.phase_executors)

    def run(self, question: str, resume: bool = False) -> dict:
        from .service import AgentService
        from pathlib import Path
        svc = AgentService(self.chain, state_dir=Path(self.state_dir))
        report = svc.run(question, resume=resume)
        return {
            "schema": "meta_dgtf_agent.v1_chain_team.v1",
            "question": question,
            "total": report,
            "chain_order": list(self.chain.order),
            "phase_results": {
                k: {"ok": v.ok, "summary": v.summary,
                    "evidence": v.evidence, "carry": v.carry}
                for k, v in self.chain.phase_results.items()
            },
        }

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
        from .composer import OutputComposer
        from .contracts import AgentGoal, AgentStatus, StepResult
        from .scheduler import AgentPlan
        from .state import AgentState
        from .team_state import TeamStateMachine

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
        from .composer import OutputComposer
        report = OutputComposer().compose(state)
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
            from .synthesis import TeamSynthesizer
            result["synthesis"] = TeamSynthesizer().synthesize(result)
        except Exception:  # noqa: BLE001
            result["synthesis"] = {}
        return result
