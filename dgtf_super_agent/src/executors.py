# -*- coding: utf-8 -*-
"""Agent StepExecutor 实现：V2 / LLM / Tool。"""
from __future__ import annotations

import json
import re
from typing import Any, Callable

from .contracts import AgentStep, StepResult, ToolCall, ToolRegistry
from .state import AgentState


def _obj(raw: Any) -> dict:
    s = str(raw or "").strip()
    try:
        d = json.loads(s)
        return d if isinstance(d, dict) else {}
    except Exception:
        m = re.search(r"\{.*\}", s, re.S)
        if not m:
            return {}
        try:
            d = json.loads(m.group(0))
            return d if isinstance(d, dict) else {}
        except Exception:
            return {}


class V2StandaloneExecutorAdapter:
    """把 V2StandaloneLayerExecutor.execute(entry, rounds, ctx) 映射成 StepExecutor。"""

    def __init__(self, executor: Any, rounds: dict | None = None):
        self.executor = executor
        self.rounds = dict(rounds or {})

    def execute(self, step: AgentStep, state: AgentState) -> StepResult:
        rounds = int(self.rounds.get(step.step_id, 1) or 1)
        ctx = {"question": state.goal.question, "carry": list(state.carry),
               "state": state}
        _llm = getattr(self.executor, "llm", None)
        _t0 = int(getattr(_llm, "total_tokens", 0) or 0)
        raw = self.executor.execute(step.step_id, rounds, ctx)
        _t1 = int(getattr(_llm, "total_tokens", 0) or 0)
        return _from_v2(step, raw, max(0, _t1 - _t0))


def _from_v2(step: AgentStep, raw: Any, tokens: int = 0) -> StepResult:
    if isinstance(raw, StepResult):
        return raw
    if not isinstance(raw, dict):
        return StepResult(step_id=step.step_id, ok=bool(raw),
                          summary=str(raw or "")[:1000], data={"raw": raw})
    summary = ""
    for k in ("rendered", "synthesis", "answer", "summary"):
        if str(raw.get(k) or "").strip():
            summary = str(raw.get(k))
            break
    if not summary:
        cl = raw.get("closure") or {}
        if isinstance(cl, dict) and cl.get("decision"):
            summary = str(cl.get("decision"))
    evidence = []
    for k in ("provenance", "evidence", "candidates"):
        v = raw.get(k)
        if isinstance(v, list) and v:
            evidence = v[:12]
            break
    carry = []
    sc = raw.get("_self_check") or raw.get("self_check") or {}
    if isinstance(sc, dict) and isinstance(sc.get("carry"), list):
        carry = [str(x)[:160] for x in sc["carry"][:4]]
    stop = bool(raw.get("stop") or str(raw.get("stop_reason") or "").strip())
    signal = {}
    for k in ("candidates", "suspensions", "threads", "actions", "answers"):
        if isinstance(raw.get(k), list):
            signal[k] = raw.get(k)
    cl = raw.get("closure") or {}
    if isinstance(cl, dict) and cl.get("decision"):
        signal["decision"] = str(cl.get("decision"))
    signal["v2_keys"] = sorted(raw.keys())[:30]
    return StepResult(step_id=step.step_id, ok=bool(summary or evidence),
                      summary=summary[:4000], evidence=evidence,
                      carry=carry, stop=stop, data=signal, tokens=int(tokens or 0))


class LLMStepExecutor:
    """用 LLM 执行单个步骤；client 需实现 complete(system,user,json_mode=True)->str。"""

    def __init__(self, client: Any):
        self.client = client

    def execute(self, step: AgentStep, state: AgentState) -> StepResult:
        system = (
            "你是 Meta-DGTF-Agent 的步骤执行器。只输出 JSON。\n"
            "字段：summary(string), evidence(array), carry(array), stop(boolean), data(object)。\n"
            "不编造证据；不确定处写入 carry；不把未做写成已做。"
        )
        user = (
            "目标：%s\n阶段：%s\n步骤：%s\n指令：%s\n"
            "上一阶段 carry：%s\n只输出 JSON。" % (
                state.goal.question, step.phase.value, step.title,
                step.instruction, json.dumps(state.carry, ensure_ascii=False))
        )
        obj = _obj(self.client.complete(system, user, json_mode=True))
        if not obj:
            return StepResult(step_id=step.step_id, ok=False,
                              errors=["llm_json_unparseable"])
        return StepResult(
            step_id=step.step_id, ok=bool(obj.get("ok", True)),
            summary=str(obj.get("summary") or "")[:4000],
            evidence=list(obj.get("evidence") or [])[:20],
            errors=list(obj.get("errors") or []),
            carry=[str(x)[:160] for x in (obj.get("carry") or [])[:6]],
            stop=bool(obj.get("stop")),
            data=dict(obj.get("data") or {}),
            tokens=int(obj.get("tokens") or 0),
        )


class ToolStepExecutor:
    """固定工具步骤；危险工具必须显式批准。"""

    def __init__(self, registry: ToolRegistry, tool: str,
                 args_builder: Callable[[AgentStep, AgentState], dict] | None = None,
                 dangerous: bool = False,
                 approve: Callable[[AgentStep, dict], bool] | None = None,
                 approvals=None):
        self.registry = registry
        self.tool = tool
        self.args_builder = args_builder or (lambda step, state: {})
        self.dangerous = bool(dangerous)
        self.approve = approve or (lambda step, args: False)
        self.approvals = approvals

    def execute(self, step: AgentStep, state: AgentState) -> StepResult:
        args = dict(self.args_builder(step, state) or {})
        if self.dangerous:
            _ok = self.approve(step, args)
            if not _ok and self.approvals is not None:
                _ok = bool(self.approvals.is_approved(self.tool, args))
            if not _ok:
                aid = ""
                if self.approvals is not None:
                    try:
                        aid = str(self.approvals.request(
                            self.tool, args, "危险工具审批").get("id") or "")
                    except Exception:  # noqa: BLE001
                        aid = ""
                return StepResult(step_id=step.step_id, ok=False, stop=True,
                                  errors=["approval_required"],
                                  summary="工具调用需要人工批准",
                                  data={"tool": self.tool,
                                        "requires_approval": True,
                                        "approval_id": aid})
        res = self.registry.call(ToolCall(tool=self.tool, args=args,
                                          call_id=step.step_id))
        return StepResult(step_id=step.step_id, ok=res.ok,
                          summary=str(res.output)[:2000] if res.ok else "",
                          errors=[] if res.ok else [res.error],
                          data={"tool": self.tool, "tool_audit": res.audit,
                                "requires_approval": self.dangerous})
