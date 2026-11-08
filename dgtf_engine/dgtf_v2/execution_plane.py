# -*- coding: utf-8 -*-
"""V2 执行平面（Phase 1）。

定位
----
V2ExecutionPlane 拥有 run 生命周期与层调度；真正的单层生成由一个
LayerExecutor 适配器提供。Phase 1 只要求：

    V2 owns run / order / rounds / stop
    V1 only provides execute(entry, rounds, ctx)

答案组装（AnswerComposer）是 Phase 2，本模块不伪装已经接管答案。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, Optional, Protocol


@dataclass(frozen=True)
class V2RunPlan:
    question: str
    order: list[str]
    rounds: dict[str, int] = field(default_factory=dict)
    stop: str = "four_layers_done"
    policy: str = "dialectic"

    def rounds_for(self, entry: str) -> int:
        try:
            return max(1, int((self.rounds or {}).get(entry, 1)))
        except (TypeError, ValueError):
            return 1


class LayerExecutor(Protocol):
    """单层执行器协议；V1LayerAdapter 是 Phase 1 的默认实现。"""

    def execute(self, entry: str, rounds: int, ctx: dict) -> Any:
        ...


class V1LayerAdapter:
    """把现有引擎的 _run_layer 暴露成 LayerExecutor。

    只做单层生成；不决定顺序、圈数、停止点。
    """

    def __init__(self, engine: Any):
        self.engine = engine

    def execute(self, entry: str, rounds: int, ctx: dict) -> Any:
        view = self.engine._run_layer(entry, rounds)
        # 下游层会读上游 _results；适配器只做单层执行，不决定顺序。
        try:
            if isinstance(getattr(self.engine, "_results", None), dict):
                self.engine._results[entry] = view
        except Exception:  # noqa: BLE001
            pass
        return view


@dataclass
class V2RunResult:
    schema: str
    question: str
    execution_plane: str
    policy: str
    order: list[str]
    rounds: dict[str, int]
    stop: str
    results: dict[str, Any]

    def to_dict(self) -> dict:
        return {
            "schema": self.schema,
            "question": self.question,
            "execution_plane": self.execution_plane,
            "policy": self.policy,
            "order": list(self.order),
            "rounds": dict(self.rounds),
            "stop": self.stop,
            "results": dict(self.results),
        }


class V2ExecutionPlane:
    """Phase 1：V2 拥有 run/dispatch，LayerExecutor 只做单层生成。"""

    SCHEMA = "dgtf.v2_execution_plane.v1"

    def __init__(self, executor: LayerExecutor,
                 layer_scheduler: Any = None,
                 stop_when: Optional[Any] = None):
        self.executor = executor
        self.layer_scheduler = layer_scheduler
        self.stop_when = stop_when

    def _gate(self, entry: str, results: dict) -> bool:
        """层状态机放行判定；无调度器时一律执行。"""
        ls = self.layer_scheduler
        if ls is None or not hasattr(ls, "before_layer"):
            return True
        try:
            rec = ls.before_layer(entry, results) or {}
        except Exception:  # noqa: BLE001
            return True
        if rec.get("action") == "skip" and getattr(ls, "enforce", False):
            return False
        return True

    def _after(self, entry: str, results: dict) -> None:
        ls = self.layer_scheduler
        if ls is None or not hasattr(ls, "after_layer"):
            return
        try:
            ls.after_layer(entry, results.get(entry))
        except Exception:  # noqa: BLE001
            pass

    def run(self, plan: V2RunPlan) -> V2RunResult:
        if not plan.order:
            raise ValueError("V2RunPlan.order 不能为空")
        results: dict[str, Any] = {}
        order: list[str] = []
        ctx = {
            "question": plan.question,
            "policy": plan.policy,
            "execution_plane": "v2",
        }
        for entry in plan.order:
            if not self._gate(entry, results):
                continue
            rounds = plan.rounds_for(entry)
            results[entry] = self.executor.execute(entry, rounds, ctx)
            order.append(entry)
            self._after(entry, results)
            if self.stop_when is not None and self.stop_when(results):
                break
        return V2RunResult(
            schema=self.SCHEMA,
            question=plan.question,
            execution_plane="v2",
            policy=plan.policy,
            order=order,
            rounds={e: plan.rounds_for(e) for e in order},
            stop=plan.stop,
            results=results,
        )
