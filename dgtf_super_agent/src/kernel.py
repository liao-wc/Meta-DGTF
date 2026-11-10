# -*- coding: utf-8 -*-
"""Agent Kernel：V2ExecutionPlane/RoundScheduler/checkpoint 的 Agent 化接口。"""
from __future__ import annotations

import json
import time
from pathlib import Path

from .contracts import (AgentGoal, AgentStatus, AgentStep, Guard,
                        Memory, StepExecutor, StepResult)
from .guards import BasicGuard
from .memory import NullMemory
from .scheduler import AgentPlan, Budget
from .state import AgentState


class EventLog:
    def __init__(self, path: str | Path | None = None):
        self.path = Path(path) if path else None
        if self.path:
            self.path.parent.mkdir(parents=True, exist_ok=True)

    def append(self, state: AgentState, event: str, **data) -> None:
        row = {"ts": time.time(), "run_id": state.run_id,
               "event": event, "status": state.status.value,
               "current_index": state.current_index, **data}
        if self.path:
            with self.path.open("a", encoding="utf-8") as f:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")


class AgentKernel:
    def __init__(self, executor: StepExecutor, plan: AgentPlan,
                 guard: Guard | None = None, memory: Memory | None = None,
                 budget: Budget | None = None,
                 checkpoint_path: str | Path | None = None,
                 event_path: str | Path | None = None,
                 on_step=None):
        self.executor = executor
        self.plan = plan
        self.guard = guard or BasicGuard()
        self.memory = memory or NullMemory()
        self.budget = budget or Budget(max_steps=max(1, len(plan.steps)))
        self.checkpoint_path = Path(checkpoint_path) if checkpoint_path else None
        self.events = EventLog(event_path)
        self.on_step = on_step

    def _notify(self, kind: str, step: AgentStep, state: AgentState, **data) -> None:
        if not self.on_step:
            return
        try:
            self.on_step(kind, step, state, **data)
        except Exception:  # noqa: BLE001
            pass

    def _new_state(self) -> AgentState:
        return AgentState(run_id="", goal=self.plan.goal,
                          steps=list(self.plan.steps))

    def _checkpoint(self, state: AgentState) -> None:
        if self.checkpoint_path:
            state.save(self.checkpoint_path)

    def run(self, resume: str | Path | None = None) -> AgentState:
        state = (AgentState.load(resume) if resume else self._new_state())
        state.status = AgentStatus.RUNNING
        state.touch()
        self.events.append(state, "run_start", goal=state.goal.question)
        idx = max(0, int(state.current_index or 0))
        while idx < len(state.steps):
            stop = self.budget.exceeded(
                steps=len(state.outcomes), calls=state.calls,
                tokens=state.tokens,
                wall=time.time() - float(state.started_at or time.time()))
            if stop:
                state.status = AgentStatus.BLOCKED
                state.stop_reason = "budget:" + stop
                self._checkpoint(state)
                self.events.append(state, "budget_stop", reason=state.stop_reason)
                return state
            step = state.steps[idx]
            step.carry = list(state.carry or [])
            state.current_index = idx
            self.events.append(state, "step_start", step=step.step_id)
            self._notify("start", step, state)
            try:
                result = self.executor.execute(step, state)
            except Exception as exc:  # noqa: BLE001
                result = StepResult(step_id=step.step_id, ok=False,
                                    errors=["%s: %s" % (type(exc).__name__, exc)])
            decision = self.guard.check(step, result, state)
            if bool((result.data or {}).get("requires_approval")):
                state.status = AgentStatus.BLOCKED
                state.stop_reason = "approval_required"
                state.touch()
                self._checkpoint(state)
                self.events.append(state, "approval_required",
                                   step=step.step_id,
                                   approval_id=str((result.data or {}).get("approval_id") or ""))
                self._notify("blocked", step, state, result=result)
                return state
            state.outcomes.append(result)
            state.calls += 1
            state.tokens += int(getattr(result, "tokens", 0) or 0)
            state.carry = list(decision.carry or result.carry or [])
            self.memory.remember(step, result)
            self.events.append(state, "step_end", step=step.step_id,
                               ok=result.ok, summary=result.summary[:300],
                               guard_reason=decision.reason)
            self._notify("end", step, state, result=result)
            idx += 1
            state.current_index = idx
            state.touch()
            self._checkpoint(state)
            if result.stop or not decision.allow or decision.stop:
                state.status = (AgentStatus.DONE if result.ok
                                else AgentStatus.FAILED)
                state.stop_reason = decision.reason or "executor_stop"
                self.events.append(state, "guard_stop",
                                   reason=state.stop_reason)
                return state
        state.status = AgentStatus.DONE
        state.stop_reason = self.plan.stop_reason
        state.touch()
        self._checkpoint(state)
        self.events.append(state, "run_done", stop_reason=state.stop_reason)
        return state

    def resume(self) -> AgentState:
        if self.checkpoint_path is None:
            raise ValueError("checkpoint_path is not configured")
        return self.run(resume=self.checkpoint_path)
