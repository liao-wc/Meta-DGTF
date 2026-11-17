# -*- coding: utf-8 -*-
"""Scheduler v2 bridge: original MAPE-K/EVOI/MPC controller around LayerExecutor."""
from __future__ import annotations

import time

from dgtf_super_agent.src.dgtf_v2_port.contracts import Budget
from dgtf_super_agent.src.dgtf_v2_port.memory import MemoryLake
from dgtf_super_agent.src.dgtf_v2_port.scheduler import Scheduler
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


def run_scheduler_v2(question: str, executor, memory: MemoryLake,
                     *, max_tokens: int = 20000, max_calls: int = 12,
                     max_rounds: int = 12, max_steps: int = 12,
                     run_id: str = "") -> dict:
    t0 = time.time()
    budget = Budget(max_tokens=int(max_tokens), max_calls=int(max_calls),
                    max_rounds=int(max_rounds))
    bridge = SchedulerExecutor(executor)
    trace = Scheduler(memory).run(bridge, question, budget,
                                  max_steps=max(1, int(max_steps)),
                                  run_id=str(run_id or "native-scheduler"))
    state = trace.final_state
    closure = dict(state.closure or {}) if state else {}
    _synth = ""
    for _r in (state.results if state else []):
        if str(getattr(_r, "entry", "")) == "both":
            _synth = str((_r.artifacts or {}).get("synthesis") or "")
    answer = compose_answer(closure, (state.answers if state else []), _synth)
    ok = bool(answer.strip()) and bool(closure)
    out = {
        "schema": "meta_dgtf.native.scheduler.v1",
        "control_plane": "scheduler_v2",
        "run_id": str(run_id or "native-scheduler"),
        "question": question,
        "status": "done" if ok else "partial",
        "ok": ok,
        "error": "",
        "answer": answer,
        "closure": closure,
        "steps": len(trace.decisions),
        "results": {str(r.entry): r.to_dict() for r in (state.results if state else [])},
        "history": [r.to_dict() for r in (state.results if state else [])],
        "schedule_trace": trace.to_dict(),
        "budget": budget.to_dict(),
        "memory": memory.stats(),
        "frames": {"schema": "meta_dgtf.scheduler_v2.frames.v1",
                   "depth": 0, "root_done": bool(closure),
                   "frames": [], "note": "Scheduler v2 has no jump frames"},
        "elapsed_s": round(time.time() - t0, 3),
    }
    out["quality"] = score_native(out)
    return out
