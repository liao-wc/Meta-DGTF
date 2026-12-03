"""Meta-DGTF Super Agent：11 层架构 + 收编后的四层执行核。

旧链（v2_mainchain/route_kernel/team/service/kernel 等）已在 M2 删除；
四层类型与状态机由 dgtf_arch.four_layer 提供。
"""
try:
    from dgtf_engine.sa.headless import install as _install_headless
    _install_headless()
except Exception:
    pass

from dgtf_engine.sa.arch.four_layer import (
    AgentGoal, AgentPlan, AgentState, AgentStatus, AgentStep, OutputComposer,
    Phase, StatefulChainTeam, StepResult, TeamStateMachine, TeamSynthesizer,
)
from dgtf_engine.sa.llm import OpenAICompatibleClient
from dgtf_engine.sa.version import VERSION

__all__ = [
    "AgentGoal", "AgentPlan", "AgentState", "AgentStatus", "AgentStep",
    "OutputComposer", "Phase", "StatefulChainTeam", "StepResult",
    "TeamStateMachine", "TeamSynthesizer", "OpenAICompatibleClient",
    "VERSION",
]
