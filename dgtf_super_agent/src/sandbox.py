# -*- coding: utf-8 -*-
"""工具权限沙箱：allow / deny / approval / 调用预算。"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

from .contracts import ToolCall, ToolResult


@dataclass
class ToolPermissionPolicy:
    allow: set[str] = field(default_factory=set)
    deny: set[str] = field(default_factory=set)
    require_approval: set[str] = field(default_factory=set)
    max_calls: int = 20
    calls: int = 0

    def decide(self, tool: str) -> str:
        if tool in self.deny:
            return "deny"
        if self.allow and tool not in self.allow:
            return "deny"
        if self.calls >= self.max_calls:
            return "budget"
        if tool in self.require_approval:
            return "approval"
        return "allow"

    def consume(self) -> None:
        self.calls += 1


class SafeToolRegistry:
    def __init__(self, base, policy: ToolPermissionPolicy | None = None,
                 approve: Callable[[ToolCall], bool] | None = None):
        self.base = base
        self.policy = policy or ToolPermissionPolicy()
        self.approve = approve or (lambda call: False)

    def list_tools(self):
        return self.base.list_tools()

    def call(self, call: ToolCall) -> ToolResult:
        decision = self.policy.decide(call.tool)
        if decision == "deny":
            return ToolResult(ok=False, error="tool_denied:" + call.tool,
                              audit={"decision": decision, "tool": call.tool})
        if decision == "budget":
            return ToolResult(ok=False, error="tool_budget_exceeded",
                              audit={"decision": decision, "tool": call.tool})
        if decision == "approval" and not self.approve(call):
            return ToolResult(ok=False, error="approval_required",
                              audit={"decision": decision, "tool": call.tool})
        self.policy.consume()
        res = self.base.call(call)
        res.audit = dict(res.audit or {})
        res.audit["permission"] = decision
        return res
