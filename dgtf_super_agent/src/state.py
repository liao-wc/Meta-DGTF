# -*- coding: utf-8 -*-
"""可序列化 Agent 状态：对应 V2 checkpoint/resume。"""
from __future__ import annotations

import json
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path

from .contracts import AgentGoal, AgentStatus, AgentStep, StepResult


@dataclass
class AgentState:
    run_id: str
    goal: AgentGoal
    status: AgentStatus = AgentStatus.PENDING
    current_index: int = 0
    steps: list[AgentStep] = field(default_factory=list)
    outcomes: list[StepResult] = field(default_factory=list)
    carry: list[str] = field(default_factory=list)
    calls: int = 0
    tokens: int = 0
    started_at: float = field(default_factory=time.time)
    updated_at: float = field(default_factory=time.time)
    stop_reason: str = ""
    error: str = ""

    def __post_init__(self) -> None:
        if not self.run_id:
            self.run_id = "agent-" + str(int(time.time() * 1000))

    def touch(self) -> None:
        self.updated_at = time.time()

    def to_dict(self) -> dict:
        d = asdict(self)
        d["status"] = self.status.value
        d["steps"] = [asdict(s) | {"phase": s.phase.value} for s in self.steps]
        d["outcomes"] = [asdict(o) for o in self.outcomes]
        d["goal"] = asdict(self.goal)
        return d

    @classmethod
    def from_dict(cls, d: dict) -> "AgentState":
        from .contracts import Phase
        goal = AgentGoal(**dict(d.get("goal") or {}))
        steps = [
            AgentStep(step_id=s["step_id"], phase=Phase(s["phase"]),
                      title=s.get("title", ""), instruction=s.get("instruction", ""),
                      carry=list(s.get("carry") or []))
            for s in (d.get("steps") or [])
        ]
        outcomes = [StepResult(**dict(o)) for o in (d.get("outcomes") or [])]
        st = cls(run_id=str(d.get("run_id") or ""), goal=goal,
                 status=AgentStatus(str(d.get("status") or "pending")),
                 current_index=int(d.get("current_index") or 0),
                 steps=steps, outcomes=outcomes,
                 carry=list(d.get("carry") or []),
                 calls=int(d.get("calls") or 0), tokens=int(d.get("tokens") or 0),
                 started_at=float(d.get("started_at") or time.time()),
                 updated_at=float(d.get("updated_at") or time.time()),
                 stop_reason=str(d.get("stop_reason") or ""),
                 error=str(d.get("error") or ""))
        return st

    def save(self, path: str | Path) -> None:
        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(self.to_dict(), ensure_ascii=False, indent=2),
                     encoding="utf-8")

    @classmethod
    def load(cls, path: str | Path) -> "AgentState":
        return cls.from_dict(json.loads(Path(path).read_text(encoding="utf-8")))
