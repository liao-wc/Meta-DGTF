# -*- coding: utf-8 -*-
"""Agent 服务边界：App/DSH 以后只依赖这一个 JSON-in/JSON-out 接口。"""
from __future__ import annotations

import json
from pathlib import Path

from .composer import OutputComposer
from .contracts import AgentGoal
from .kernel import AgentKernel
from .memory import JsonlMemory
from .scheduler import AgentPlan, Budget


class AgentService:
    def __init__(self, executor, plan_factory=None, state_dir=".agent_state",
                 budget=None):
        self.executor = executor
        self.plan_factory = plan_factory or (lambda goal: AgentPlan.four_phase(goal))
        self.state_dir = Path(state_dir)
        self.budget = budget or Budget()
        self.composer = OutputComposer()

    def run(self, question: str, resume: bool = False, on_step=None) -> dict:
        goal = AgentGoal(question=str(question))
        plan = self.plan_factory(goal)
        self.state_dir.mkdir(parents=True, exist_ok=True)
        kernel = AgentKernel(
            self.executor, plan,
            memory=JsonlMemory(self.state_dir / "memory.jsonl"),
            budget=self.budget,
            checkpoint_path=self.state_dir / "checkpoint.json",
            event_path=self.state_dir / "events.jsonl",
            on_step=on_step,
        )
        state = kernel.resume() if resume else kernel.run()
        report = self.composer.compose(state)
        self.state_dir.joinpath("report.json").write_text(
            json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        return report
