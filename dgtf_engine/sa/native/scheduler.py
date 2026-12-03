# -*- coding: utf-8 -*-
"""Scheduler v2 bridge: original MAPE-K/EVOI/MPC controller around LayerExecutor.

The controller loop is a faithful copy of Scheduler.run with two additions:
wall-clock and cost caps are checked before starting another layer.
"""
from __future__ import annotations

import time

from dgtf_super_agent.src.dgtf_v2_port.contracts import (
    ENTRY_ORDER, LAYER_CONTRACTS, Budget, LayerState, validate_result)
from dgtf_super_agent.src.dgtf_v2_port.memory import MemoryLake
from dgtf_super_agent.src.dgtf_v2_port.scheduler import (
    ScheduleTrace, Scheduler, WorldState)

from .compose import compose_answer
from .quality import score_native


class SchedulerExecutor:
    """Adapts a LayerExecutor to Scheduler's (Action, WorldState) protocol."""

    def __init__(self, executor):
        self.executor = executor
        self.last = {}

    def execute(self, action, state):
        entry = str(action.entry or "")
        views = {
            "0": {"candidates": list(state.aspects),
                  "amps": list(state.aspects)},
            "1": {"candidates": list(state.answers),
                  "provenance": [str(x) for x in state.answers[:8]]},
            "both": {"threads": list(state.conflicts)},
            "all": {"actions": list((state.closure or {}).get("actions") or []),
                    "decision": str((state.closure or {}).get("decision") or "")},
        }
        rounds = {k: int(v.rounds) for k, v in state.layers.items()}
        ctx = {"question": state.question, "entry": entry,
               "rounds": rounds, "views": views,
               "results": {k: dict(v.to_dict()) for k, v in self.last.items()},
               "schedule_action": {"entry": entry, "rounds": int(action.rounds)}}
        result = self.executor.execute(entry, ctx)
        self.last[entry] = result
        return result

    @property
    def cost_cny(self) -> float:
        return float(getattr(self.executor, "cost_cny", 0.0) or 0.0)


def _closure_complete(closure: dict) -> bool:
    return all((closure or {}).get(k) for k in (
        "decision", "actions", "not_do", "residual_risks", "provenance"))


def run_scheduler_v2(question: str, executor, memory: MemoryLake,
                     *, max_tokens: int = 20000, max_calls: int = 12,
                     max_rounds: int = 12, max_steps: int = 12,
                     max_wall_s: float = 180.0,
                     max_cost_cny: float = 1.0,
                     run_id: str = "") -> dict:
    t0 = time.time()
    budget = Budget(max_tokens=int(max_tokens), max_calls=int(max_calls),
                    max_rounds=int(max_rounds))
    bridge = SchedulerExecutor(executor)
    sched = Scheduler(memory)
    state = WorldState(question=question,
                       layers={e: LayerState(e) for e in ENTRY_ORDER},
                       budget=budget)
    trace = ScheduleTrace(priors=memory.scheduler_priors())
    stop = ""
    error = ""
    for _ in range(max(1, int(max_steps))):
        if max_cost_cny and bridge.cost_cny >= float(max_cost_cny):
            stop = "费用预算耗尽"
            error = "cost_budget_exhausted"
            break
        if max_wall_s and (time.time() - t0) >= float(max_wall_s):
            stop = "墙钟预算耗尽"
            error = "wall_budget_exhausted"
            break
        flags = sched.analyze(state)
        if flags:
            state.notes = flags
        decision = sched.plan(state)
        if decision is None:
            if all(state.layers[e].status == "done" for e in ENTRY_ORDER):
                stop = "四层均已完成"
            else:
                stop = "无合法动作（依赖/预算/层状态阻断）"
                error = "no_legal_action"
            break
        action = decision.action
        trace.decisions.append(decision)
        try:
            result = bridge.execute(action, state)
            validate_result(LAYER_CONTRACTS[action.entry], result)
        except Exception as exc:  # noqa: BLE001
            error = "%s: %s" % (type(exc).__name__, str(exc)[:300])
            stop = "层执行/契约失败"
            break
        if not state.budget.can(result.calls, result.tokens, action.rounds):
            stop = "预算不足，拒绝执行：" + action.template()
            error = "budget_exhausted"
            break
        state.budget.spend(result.calls, result.tokens, action.rounds)
        sched._absorb(state, result)
        trace.results.append(result)
        q = sched.quality(state)
        try:
            memory.record_outcome(
                run_id=str(run_id or "native-scheduler"),
                template=action.template(), quality=q,
                calls=result.calls, tokens=result.tokens,
                success=(state.layers[action.entry].status == "done"))
        except Exception:
            pass
        if max_cost_cny and bridge.cost_cny >= float(max_cost_cny):
            stop = "费用预算耗尽"
            error = "cost_budget_exhausted"
            break
        if all(state.layers[e].status == "done" for e in ENTRY_ORDER):
            stop = "四层均已完成"
            break
        if state.budget.remaining()["calls"] <= 0:
            stop = "调用预算耗尽"
            error = "budget_exhausted"
            break
    if not stop:
        stop = "达到步数上限"
    trace.stop_reason = stop
    trace.quality = sched.quality(state)
    trace.final_state = state
    trace.priors = memory.scheduler_priors()
    closure = dict(state.closure or {})
    _synth = ""
    for _r in state.results:
        if str(getattr(_r, "entry", "")) == "both":
            _synth = str((_r.artifacts or {}).get("synthesis") or "")
    answer = compose_answer(closure, state.answers, _synth)
    done = (not error) and _closure_complete(closure) and bool(answer.strip())
    status = "blocked" if error else ("done" if done else "partial")
    out = {
        "schema": "meta_dgtf.native.scheduler.v1",
        "control_plane": "scheduler_v2",
        "run_id": str(run_id or "native-scheduler"),
        "question": question,
        "status": status,
        "ok": bool(done),
        "error": error,
        "answer": answer,
        "closure": closure,
        "steps": len(trace.decisions),
        "results": {str(r.entry): r.to_dict() for r in state.results},
        "history": [r.to_dict() for r in state.results],
        "schedule_trace": trace.to_dict(),
        "budget": budget.to_dict(),
        "max_wall_s": float(max_wall_s or 0),
        "max_cost_cny": float(max_cost_cny or 0),
        "cost_cny": round(bridge.cost_cny, 6),
        "memory": memory.stats(),
        "frames": {"schema": "meta_dgtf.scheduler_v2.frames.v1",
                   "depth": 0, "root_done": bool(closure),
                   "frames": [], "note": "Scheduler v2 has no jump frames"},
        "elapsed_s": round(time.time() - t0, 3),
    }
    out["quality"] = score_native(out)
    return out
