# -*- coding: utf-8 -*-
"""工具运行时骨架：对应 V2 runtime / V2ToolAgent 的位置。"""
from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any, Callable

from .contracts import ToolCall, ToolResult, ToolSpec


@dataclass
class FunctionTool:
    spec: ToolSpec
    fn: Callable[..., Any]


class SimpleToolRegistry:
    def __init__(self):
        self._tools: dict[str, FunctionTool] = {}
        self.audit: list[dict] = []

    def register(self, spec: ToolSpec, fn: Callable[..., Any]) -> None:
        self._tools[spec.name] = FunctionTool(spec=spec, fn=fn)

    def list_tools(self) -> list[ToolSpec]:
        return [t.spec for t in self._tools.values()]

    def call(self, call: ToolCall) -> ToolResult:
        t0 = time.time()
        tool = self._tools.get(call.tool)
        if tool is None:
            res = ToolResult(ok=False, error="unknown_tool:" + call.tool)
        else:
            try:
                out = tool.fn(**dict(call.args or {}))
                res = ToolResult(ok=True, output=out)
            except Exception as exc:  # noqa: BLE001
                res = ToolResult(ok=False, error="%s: %s" % (type(exc).__name__, exc))
        res.audit = {"tool": call.tool, "call_id": call.call_id,
                     "wall_s": round(time.time() - t0, 4)}
        self.audit.append(dict(res.audit))
        return res


class DryRunExecutor:
    """没有 LLM/工具时的骨架执行器：按 phase 产出可验证的模拟结果。

    它只用于验证 Agent Kernel 的调度/checkpoint/guard 链路，
    不冒充真实推理结果。
    """

    def execute(self, step, state):
        from .contracts import StepResult
        return StepResult(
            step_id=step.step_id, ok=True,
            summary="[dry-run] 已完成阶段 %s：%s" % (step.phase.value, step.title),
            evidence=[{"kind": "dry-run", "phase": step.phase.value}],
            carry=["下一阶段继承本阶段的未决项"] if step.step_id == "1" else [],
            stop=False,
            data={"dry_run": True},
        )
