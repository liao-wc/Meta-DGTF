# -*- coding: utf-8 -*-
"""Guard 骨架：对应 V2 PromptGuards / quality gate 的位置。"""
from __future__ import annotations

from .contracts import AgentStep, GuardDecision, StepResult
from .state import AgentState


class BasicGuard:
    """最小守卫：错误可停、空结果可停、其余放行。"""

    def __init__(self, fail_fast: bool = False):
        self.fail_fast = bool(fail_fast)

    def check(self, step: AgentStep, result: StepResult,
              state: AgentState) -> GuardDecision:
        if result.errors and self.fail_fast:
            return GuardDecision(allow=False, stop=True,
                                 reason="step_error:" + result.errors[0])
        if result.stop:
            return GuardDecision(allow=True, stop=True,
                                 reason="executor_stop:" + step.step_id)
        if not result.summary.strip():
            return GuardDecision(allow=False, stop=True,
                                 reason="empty_result:" + step.step_id)
        return GuardDecision(allow=True, carry=list(result.carry or []))


class EvidenceGuard:
    """要求研究层之后至少有一条证据；行动层不强制。"""

    def check(self, step: AgentStep, result: StepResult,
              state: AgentState) -> GuardDecision:
        if str(step.phase.value if hasattr(step.phase, "value") else step.phase) == "1":
            if not result.evidence:
                return GuardDecision(allow=True, stop=False,
                                     reason="research_without_evidence",
                                     carry=["研究层没有可核证据，下一步必须补证或标未决"])
        return BasicGuard().check(step, result, state)
