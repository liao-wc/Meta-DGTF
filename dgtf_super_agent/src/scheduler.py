# -*- coding: utf-8 -*-
"""Agent 计划与预算：对应 V2 的 RunPlan / RoundScheduler 位置。"""
from __future__ import annotations

from dataclasses import dataclass, field

from .contracts import AgentGoal, AgentStep, Phase


@dataclass
class Budget:
    max_steps: int = 8
    max_calls: int = 40
    max_tokens: int = 240000
    max_wall_seconds: float = 900.0

    def exceeded(self, *, steps: int = 0, calls: int = 0,
                 tokens: int = 0, wall: float = 0.0) -> str:
        if self.max_steps and steps >= self.max_steps:
            return "max_steps"
        if self.max_calls and calls >= self.max_calls:
            return "max_calls"
        if self.max_tokens and tokens >= self.max_tokens:
            return "max_tokens"
        if self.max_wall_seconds and wall >= self.max_wall_seconds:
            return "max_wall_seconds"
        return ""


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
