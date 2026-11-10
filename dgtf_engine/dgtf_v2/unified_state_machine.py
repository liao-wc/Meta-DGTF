# -*- coding: utf-8 -*-
"""One Super-Agent state machine for Agent + main-chain layers.

The unified machine owns a single ExecutionState. LayerScheduler is embedded as
a subordinate executor/state view, not a second top-level state machine.
"""
from .execution_state import (new_execution, set_agent_phase,
                              set_mainchain_layers, set_review, snapshot)
from .layer_state_machine import LayerScheduler

SCHEMA = "meta_dgtf.unified_state_machine.v1"


class UnifiedSuperAgentStateMachine:
    def __init__(self, run_id: str = "", question: str = ""):
        self.run_id = str(run_id or "")
        self.question = str(question or "")
        self.execution = new_execution(self.run_id)
        self.layers = LayerScheduler(self.question)
        self.layers.attach_execution(self.execution)
        self.agent_closed = False
        self.final_status_override = ""

    def agent_phase(self, phase: str, status: str = "done", data: dict | None = None) -> dict:
        row = set_agent_phase(self.execution, phase, status, data)
        self.layers.ingest_agent_execution(self.execution, max_phases=200)
        return row

    def mainchain_layers(self, layers, closure: dict | None = None) -> dict:
        self.layers.record_to_execution(self.execution)
        set_mainchain_layers(self.execution, layers, closure or {})
        return dict(self.execution.get("mainchain") or {})

    def review(self, review: dict) -> dict:
        out = self.layers.note_review(review)
        self.execution = self.layers.execution
        set_review(self.execution, out, plane="both")
        return out

    def close(self, status: str = "done") -> dict:
        self.agent_closed = True
        snap = snapshot(self.execution)
        snap["final_status"] = str(status)
        return snap

    def snapshot(self) -> dict:
        return {
            "schema": SCHEMA,
            "run_id": self.run_id,
            "question": self.question,
            "single_state_machine": True,
            "execution": snapshot(self.execution),
            "layers": self.layers.snapshot(),
            "final_status": (self.final_status_override
                             or ("done" if self.agent_closed else "running")),
        }
