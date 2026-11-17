# -*- coding: utf-8 -*-
"""Execution-plane adapters for the native DGTF runtime.

A LayerExecutor receives the layer entry and a read-only context, and returns
a contract-valid LayerResult. ReferenceExecutor is deterministic and is used
for architecture tests; it never pretends to be an LLM.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from dgtf_super_agent.src.dgtf_v2_port.contracts import (
    LayerResult, LayerState)


class LayerExecutor(Protocol):
    def execute(self, entry: str, context: dict) -> LayerResult: ...


def _view_from_result(entry: str, result: LayerResult) -> dict:
    a = dict(result.artifacts or {})
    if entry == "0":
        return {"candidates": list(a.get("aspect_map") or []),
                "amps": list(a.get("suspensions") or []),
                "suspensions": list(a.get("suspensions") or [])}
    if entry == "1":
        return {"candidates": list(a.get("answer_set") or []),
                "provenance": list(a.get("citations") or []),
                "abstentions": list(a.get("abstentions") or [])}
    if entry == "both":
        graph = dict(a.get("argument_graph") or {})
        return {"threads": list(a.get("tension_set") or []),
                "adjudications": list(graph.get("defeated") or []),
                "candidates": list(graph.get("claims") or [])}
    if entry == "all":
        return {"actions": list(a.get("actions") or []),
                "residual_risks": list(a.get("residual_risks") or []),
                "not_do": list(a.get("not_do") or []),
                "decision": str(a.get("decision") or ""),
                "provenance": list(a.get("provenance") or [])}
    return {}


@dataclass
class ReferenceExecutor:
    """Deterministic reference execution; mirrors the V2 reference orchestrator."""
    suspensions_n: int = 0
    tension_n: int = 0
    with_actions: bool = True

    def execute(self, entry: str, context: dict) -> LayerResult:
        q = str(context.get("question") or "")
        rounds = int((context.get("rounds") or {}).get(entry, 0)) + 1
        if entry == "0":
            aspects = [{"id": "A%d" % i, "aspect": "方面-%d" % i,
                        "polarity": "阴" if i % 2 else "阳",
                        "novelty": round(max(0.05, 0.7 - 0.1 * i), 3),
                        "evidence": "ref-%d" % i}
                       for i in range(1, 4)]
            suspensions = [{"target": "A%d" % (i + 1), "reason": "待定",
                            "status": "active"} for i in range(self.suspensions_n)]
            art = {"aspect_map": aspects, "suspensions": suspensions,
                   "probe_queue": [{"question": "方面%d 的反面？" % i}
                                   for i in range(1, 3)],
                   "novelty_curve": [0.2, 0.4, 0.55][:rounds]}
            st = LayerState("0", rounds=rounds, novelty=min(1.0, 0.2 + 0.2 * rounds),
                            status="done", cost_tokens=100)
            return LayerResult("0", art, st, calls=1, tokens=100,
                               provenance=["ref:0:%d" % rounds])
        if entry == "1":
            answers = [{"id": "Q1", "question": "可判定子问题",
                        "label": "decidable", "answer": "参考答案（条件化）",
                        "citations": ["A1"], "confidence": 0.7}]
            art = {"answer_set": answers, "abstentions": [],
                   "coverage": 1.0, "citations": ["A1"], "debt_set": []}
            st = LayerState("1", rounds=rounds, coverage=1.0,
                            status="done", cost_tokens=150)
            return LayerResult("1", art, st, calls=1, tokens=150,
                               provenance=["ref:1:%d" % rounds, "A1"])
        if entry == "both":
            tensions = [{"id": "T%d" % i, "claim_a": "C1", "claim_b": "C2",
                         "severity": 0.5, "status": "open"}
                        for i in range(1, self.tension_n + 1)]
            graph = {"claims": [{"id": "C1", "text": "参考主张", "support": ["A1"]}],
                     "attacks": [], "defeated": [],
                     "undecided": [x["id"] for x in tensions]}
            art = {"synthesis": "在条件 X 下参考主张成立；保留未决张力。",
                   "argument_graph": graph,
                   "tension_set": tensions,
                   "defeated_claims": []}
            st = LayerState("both", rounds=rounds,
                            conflicts_open=len(tensions), status="done",
                            cost_tokens=120)
            return LayerResult("both", art, st, calls=1, tokens=120,
                               provenance=["ref:both:%d" % rounds])
        if entry == "all":
            actions = ([{"owner": "研究", "deadline": "T+1",
                         "acceptance": "覆盖 Q1", "rollback": "回到上一版"}]
                       if self.with_actions else [])
            art = {"decision": "参考闭合：在条件 X 下执行方案 A。",
                   "actions": actions,
                   "not_do": ["不在证据不足时宣称确定"],
                   "residual_risks": ["未决张力仍需观察"],
                   "provenance": ["ref:0", "ref:1", "ref:both"],
                   "confidence": 0.6}
            st = LayerState("all", rounds=rounds, status="done",
                            confidence=0.6, cost_tokens=100)
            return LayerResult("all", art, st, calls=1, tokens=100,
                               provenance=list(art["provenance"]))
        raise ValueError("unknown layer: " + str(entry))
