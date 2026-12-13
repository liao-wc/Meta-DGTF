# -*- coding: utf-8 -*-
"""DGTF runtime · 最小可运行内核（纯标准库）。

它只做四件事：
1. 按 route 依次调用 potential / converge / tension / converge 四个钩子；
2. 每步做契约校验（缺字段、越权、空闭合都拒绝）；
3. 失败时回到本步之前的快照，并调用 rollback 钩子留痕；
4. 产出可序列化的 RunResult（含 usage / checkpoints / trace / errors）。

它**不**包含：LLM 调用、检索、缓存、App、Super Agent、本地模型。
"""

from __future__ import annotations

import copy
import time
from dataclasses import dataclass, field
from typing import Any, Callable

from .hooks import HookContext, HookError

SCHEMA = "dgtf.runtime.v1"
STAGES = ("0", "1", "both", "all")
STAGE_HOOK = {
    "0": "potential",
    "1": "converge",
    "both": "tension",
    "all": "converge",
}
REQUIRED = {
    "0": ("aspects",),
    "1": ("answers", "coverage"),
    "both": ("claims", "defeated", "undecided", "score"),
    "all": ("decision", "actions", "not_do", "residual_risks",
            "provenance", "confidence"),
}
LABELS = ("decidable", "partial", "undecidable")


class RuntimeContractError(RuntimeError):
    """层产物不满足契约。"""


@dataclass
class RunResult:
    ok: bool
    question: str
    route: list[str]
    artifacts: dict[str, Any]
    closure: dict[str, Any]
    usage: dict[str, Any]
    checkpoints: list[dict[str, Any]] = field(default_factory=list)
    trace: list[dict[str, Any]] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema": SCHEMA,
            "ok": bool(self.ok),
            "question": self.question,
            "route": list(self.route),
            "artifacts": self.artifacts,
            "closure": self.closure,
            "usage": self.usage,
            "checkpoints": self.checkpoints,
            "trace": self.trace,
            "errors": list(self.errors),
        }


def _default_rollback(ctx: HookContext, **_: Any) -> dict[str, Any]:
    """默认回滚：什么都不做，只报告已接受回滚请求。"""
    return {"restored": True, "stage": ctx.stage, "why": "noop"}


def _str_list(value: Any) -> list[str]:
    if not isinstance(value, (list, tuple)):
        return []
    return [str(x) for x in value if str(x).strip()]


def validate_stage(stage: str, out: Any) -> None:
    """执行面硬闸的最小版：与 dgtf_engine/dgtf_v2/contracts.py 同口径。"""
    if not isinstance(out, dict):
        raise RuntimeContractError("%s 层产物必须是 dict" % stage)
    for key in REQUIRED[stage]:
        if key not in out or out[key] is None:
            raise RuntimeContractError("%s 层缺输出：%s" % (stage, key))
    if stage == "0":
        if not _str_list(out.get("aspects")):
            raise RuntimeContractError("0 层 aspects 不能为空")
    elif stage == "1":
        answers = out.get("answers")
        if not isinstance(answers, list):
            raise RuntimeContractError("1 层 answers 必须是列表")
        for item in answers:
            if not isinstance(item, dict):
                raise RuntimeContractError("1 层 answers 元素必须是 dict")
            if item.get("label") not in LABELS:
                raise RuntimeContractError(
                    "1 层三态标签非法：%r" % (item.get("label"),))
            if item.get("label") == "decidable" and not _str_list(
                    item.get("citations")):
                raise RuntimeContractError("1 层 decidable 必须带 citations")
        try:
            coverage = float(out.get("coverage"))
        except (TypeError, ValueError):
            raise RuntimeContractError("1 层 coverage 必须是数字")
        if not (0.0 <= coverage <= 1.0):
            raise RuntimeContractError("1 层 coverage 必须在 [0,1]")
    elif stage == "both":
        score = out.get("score")
        try:
            score = float(score)
        except (TypeError, ValueError):
            raise RuntimeContractError("both 层 score 必须是数字")
        if not (0.0 <= score <= 1.0):
            raise RuntimeContractError("both 层 score 必须在 [0,1]")
        for key in ("defeated", "undecided"):
            if not isinstance(out.get(key), list):
                raise RuntimeContractError("both 层 %s 必须是列表" % key)
    elif stage == "all":
        actions = out.get("actions")
        if not isinstance(actions, list) or not actions:
            raise RuntimeContractError("all 层 actions 不能为空")
        for action in actions:
            if not isinstance(action, dict):
                raise RuntimeContractError("all 层 action 必须是 dict")
            for key in ("owner", "deadline", "acceptance", "rollback"):
                if not action.get(key):
                    raise RuntimeContractError(
                        "all 层动作缺 %s：%r" % (key, action))
        if not _str_list(out.get("not_do")):
            raise RuntimeContractError("all 层必须显式写 not_do")
        if not isinstance(out.get("residual_risks"), list):
            raise RuntimeContractError("all 层 residual_risks 必须是列表")
        if not _str_list(out.get("provenance")):
            raise RuntimeContractError("all 层必须带 provenance")


class DGTFRuntime:
    """最小 runtime；hooks 全部可替换。"""

    def __init__(self, hooks: dict[str, Callable[..., dict]] | None = None,
                 *, retry_max: int = 0) -> None:
        self.hooks: dict[str, Callable[..., dict]] = {
            "potential": lambda ctx, **kw: {},
            "converge": lambda ctx, **kw: {},
            "tension": lambda ctx, **kw: {},
            "rollback": _default_rollback,
        }
        self.hooks.update(dict(hooks or {}))
        self.retry_max = max(0, int(retry_max))

    # -- 内部 -------------------------------------------------------
    def _inputs(self, stage: str, art: dict[str, Any]) -> dict[str, Any]:
        zero = art.get("0") or {}
        one = art.get("1") or {}
        both = art.get("both") or {}
        aspects = list(zero.get("aspects") or [])
        answers = list(one.get("answers") or [])
        coverage = float(one.get("coverage") or 0.0)
        if stage == "0":
            return {}
        if stage == "1":
            return {"aspects": aspects}
        if stage == "both":
            return {"aspects": aspects, "answers": answers,
                    "coverage": coverage}
        return {
            "aspects": aspects,
            "answers": answers,
            "coverage": coverage,
            "claims": list(both.get("claims") or []),
            "defeated": list(both.get("defeated") or []),
            "undecided": list(both.get("undecided") or []),
            "tension_score": float(both.get("score") or 0.0),
            "synthesis": str(both.get("synthesis") or ""),
        }

    def _rollback(self, ctx: HookContext, snap: dict[str, Any],
                  why: str) -> dict[str, Any]:
        try:
            return dict(self.hooks["rollback"](ctx) or {})
        except Exception as exc:  # noqa: BLE001
            return {"restored": False, "why": "rollback hook failed: %s" % exc}

    # -- 主入口 -----------------------------------------------------
    def run(self, question: str, config: dict[str, Any] | None = None
            ) -> RunResult:
        cfg = dict(config or {})
        route = [str(x) for x in (cfg.get("route") or STAGES)]
        route = [x for x in route if x in STAGES]
        max_calls = int(cfg.get("max_calls") or 8)
        started = time.time()
        art: dict[str, Any] = {}
        trace: list[dict[str, Any]] = []
        checkpoints: list[dict[str, Any]] = []
        errors: list[str] = []
        calls = 0
        closure: dict[str, Any] = {}

        for stage in route:
            hook_name = STAGE_HOOK[stage]
            attempt = 1
            while True:
                if calls >= max_calls:
                    errors.append("budget_exhausted: max_calls=%d" % max_calls)
                    return self._result(False, question, route, art, closure,
                                        calls, started, checkpoints, trace,
                                        errors)
                snap = copy.deepcopy(art)
                checkpoints.append({"stage": stage, "attempt": attempt,
                                    "keys": sorted(art)})
                ctx = HookContext(question=question, stage=stage,
                                  attempt=attempt, config=cfg)
                try:
                    out = self.hooks[hook_name](ctx,
                                                **self._inputs(stage, art))
                    calls += 1
                    validate_stage(stage, out)
                except Exception as exc:  # noqa: BLE001
                    calls += 1
                    why = "%s: %s" % (type(exc).__name__, exc)
                    rb = self._rollback(ctx, snap, why)
                    trace.append({"stage": stage, "action": "rollback",
                                  "why": why, "attempt": attempt,
                                  "rollback": rb,
                                  "restored": bool(rb.get("restored"))})
                    art = copy.deepcopy(snap)
                    if attempt > self.retry_max:
                        errors.append(why)
                        return self._result(False, question, route, art,
                                            closure, calls, started,
                                            checkpoints, trace, errors)
                    trace.append({"stage": stage, "action": "retry",
                                  "why": why, "attempt": attempt + 1})
                    attempt += 1
                    continue
                art[stage] = copy.deepcopy(out)
                if stage == "all":
                    closure = copy.deepcopy(out)
                trace.append({"stage": stage, "action": "done",
                              "attempt": attempt})
                break

        usage = {"calls": calls, "wall_sec": round(time.time() - started, 3),
                 "stages": list(route)}
        ok = not errors and bool(art) and (
            "all" not in route or bool(closure))
        return RunResult(ok=ok, question=question, route=route,
                         artifacts=art, closure=closure, usage=usage,
                         checkpoints=checkpoints, trace=trace,
                         errors=errors)

    @staticmethod
    def _result(ok: bool, question: str, route: list[str],
                art: dict[str, Any], closure: dict[str, Any], calls: int,
                started: float, checkpoints: list[dict[str, Any]],
                trace: list[dict[str, Any]], errors: list[str]) -> RunResult:
        return RunResult(
            ok=ok, question=question, route=route,
            artifacts=copy.deepcopy(art), closure=copy.deepcopy(closure),
            usage={"calls": calls,
                   "wall_sec": round(time.time() - started, 3),
                   "stages": list(route)},
            checkpoints=checkpoints, trace=trace, errors=errors)
