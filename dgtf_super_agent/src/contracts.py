# -*- coding: utf-8 -*-
"""Agent 内核契约：只定义边界，不绑定 DGTF/V1/V2 任意外围。"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Protocol, runtime_checkable


class Phase(str, Enum):
    OBSERVE = "0"
    RESEARCH = "1"
    DEBATE = "both"
    INTEGRATE = "all"


class AgentStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    PAUSED = "paused"
    DONE = "done"
    FAILED = "failed"
    BLOCKED = "blocked"


@dataclass
class AgentGoal:
    question: str
    answer_contract: dict = field(default_factory=dict)
    mode: str = "agent"
    max_steps: int = 8


@dataclass
class AgentStep:
    step_id: str
    phase: Phase
    title: str
    instruction: str
    carry: list[str] = field(default_factory=list)


@dataclass
class StepResult:
    step_id: str
    ok: bool
    summary: str = ""
    evidence: list[dict] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    carry: list[str] = field(default_factory=list)
    stop: bool = False
    data: dict = field(default_factory=dict)
    tokens: int = 0


@dataclass
class GuardDecision:
    allow: bool = True
    stop: bool = False
    reason: str = ""
    carry: list[str] = field(default_factory=list)


@dataclass
class ToolSpec:
    name: str
    description: str
    input_schema: dict = field(default_factory=dict)
    dangerous: bool = False


@dataclass
class ToolCall:
    tool: str
    args: dict = field(default_factory=dict)
    call_id: str = ""


@dataclass
class ToolResult:
    ok: bool
    output: Any = None
    error: str = ""
    audit: dict = field(default_factory=dict)


@runtime_checkable
class StepExecutor(Protocol):
    """执行一个认知步骤；可由 V2 layer executor、LLM、工具或人工实现。"""
    def execute(self, step: AgentStep, state: "AgentState") -> StepResult: ...


@runtime_checkable
class Guard(Protocol):
    def check(self, step: AgentStep, result: StepResult,
              state: "AgentState") -> GuardDecision: ...


@runtime_checkable
class Memory(Protocol):
    def remember(self, step: AgentStep, result: StepResult) -> None: ...
    def recall(self, query: str, limit: int = 8) -> list[dict]: ...
    def snapshot(self) -> list[dict]: ...


@runtime_checkable
class ToolRegistry(Protocol):
    def list_tools(self) -> list[ToolSpec]: ...
    def call(self, call: ToolCall) -> ToolResult: ...
