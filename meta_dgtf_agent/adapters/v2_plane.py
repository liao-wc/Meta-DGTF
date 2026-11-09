# -*- coding: utf-8 -*-
"""V2 完全体骨架到 Agent Kernel 的适配器。

本文件只做映射：不 import 时不要求 dgtf_v2 存在。
第一阶段把 V2 的 RunPlan/ExecutionPlane 概念映射成 AgentPlan/StepExecutor；
后续可替换成真正的 V2StandaloneLayerExecutor 适配。
"""
from __future__ import annotations

from typing import Any, Callable

from ..contracts import AgentGoal, AgentStep, StepResult
from ..scheduler import AgentPlan


class V2PlaneBridge:
    CAPABILITY_MAP = {
        "V2ExecutionPlane": "AgentKernel 调度骨架",
        "RoundScheduler": "Budget / 每步 checkpoint",
        "V2StandaloneLayerExecutor": "StepExecutor（可替换）",
        "V1LayerAdapter": "不进入 Agent 内核",
        "PromptCompiler/Guards": "Guard / 输入契约",
        "V2AnswerComposer": "Output Composer",
        "runtime.py": "Tool Runtime",
        "v2_playbook.py": "Memory / Skill",
        "external_validation": "Guard / 验证",
    }

    @staticmethod
    def available() -> bool:
        try:
            import dgtf_v2.execution_plane  # noqa: F401
            return True
        except Exception:
            return False

    @staticmethod
    def describe() -> dict:
        return {"available": V2PlaneBridge.available(),
                "mapping": dict(V2PlaneBridge.CAPABILITY_MAP)}

    @staticmethod
    def build_plan(goal: AgentGoal) -> AgentPlan:
        """第一版 Agent 计划使用四阶段；不复制 V1 主链。"""
        return AgentPlan.four_phase(goal)


class V2StepExecutor:
    """把任意 V2 层执行函数包成 StepExecutor。

    adapter 只要求一个 callable：
      fn(step: AgentStep, state: AgentState) -> StepResult | dict
    这样可以在测试/离线环境注入 fake，也可以后续接 V2StandaloneLayerExecutor。
    """

    def __init__(self, fn: Callable[[AgentStep, Any], Any]):
        self.fn = fn

    def execute(self, step: AgentStep, state) -> StepResult:
        out = self.fn(step, state)
        if isinstance(out, StepResult):
            return out
        if isinstance(out, dict):
            return StepResult(step_id=step.step_id, ok=bool(out.get("ok")),
                              summary=str(out.get("summary") or ""),
                              evidence=list(out.get("evidence") or []),
                              errors=list(out.get("errors") or []),
                              carry=list(out.get("carry") or []),
                              stop=bool(out.get("stop")),
                              data=dict(out.get("data") or {}))
        return StepResult(step_id=step.step_id, ok=True,
                          summary=str(out), data={"raw": out})
