# -*- coding: utf-8 -*-
"""Run the V2 main-chain reference orchestrator under one unified state machine."""
from .orchestrator import Orchestrator
from .unified_state_machine import UnifiedSuperAgentStateMachine


class UnifiedMainchainRunner:
    def __init__(self, orchestrator=None):
        self.orchestrator = orchestrator or Orchestrator()

    def run(self, question: str, review_fn=None, repair_fn=None) -> dict:
        um = UnifiedSuperAgentStateMachine("mainchain:" + str(question)[:40], question)
        report = self.orchestrator.run(question, review_fn=review_fn,
                                       repair_fn=repair_fn)
        layers = []
        for d in report.trace.decisions:
            entry = str(getattr(d.action, "entry", "") or "")
            if entry and entry not in layers:
                layers.append(entry)
        um.mainchain_layers(layers, report.closure)
        if report.review:
            um.review(report.review)
        status = "done"
        if report.review and report.review.get("negative"):
            status = "blocked"
        snap = um.close(status)
        return {"snapshot": snap, "report": report}
