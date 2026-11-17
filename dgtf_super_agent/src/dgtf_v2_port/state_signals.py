# -*- coding: utf-8 -*-
"""语义状态信号 v0：从 packed 中区分 0/&/all 的语义状态，而不是只看计数。

边界：这是读数/审计，不直接决定生产选层；安全 skip 仍需 A/B。
"""
from __future__ import annotations


def _d(x):
    return x if isinstance(x, dict) else {}


def _l(x):
    return x if isinstance(x, list) else []


def classify(packed: dict) -> dict:
    p = _d(packed)
    views = _d(p.get("views"))
    q = _d(p.get("quality"))
    dt = _d(p.get("decision_trace"))
    qtype = str(dt.get("question_type") or "")
    reason = str(q.get("answer_ready_reason") or "")
    ready = q.get("answer_ready")
    v0 = _d(views.get("0"))
    v1 = _d(views.get("1"))
    vb = _d(views.get("both"))
    ac = _d(p.get("all_closure"))
    zero = {
        "answer_ready": ready,
        "kind": "none",
        "reason": reason[:160],
    }
    if ready is False:
        if any(k in reason for k in ("答案为空", "空答案", "无答案")):
            zero["kind"] = "no_answer"
        elif any(k in reason for k in ("未针对本题", "跑题", "偏题")):
            zero["kind"] = "off_target"
        elif any(k in reason for k in ("证据", "未覆盖", "needs_evidence")):
            zero["kind"] = "evidence_gap"
        elif any(k in reason for k in ("不可判定", "未知", "留白", "边界")):
            zero["kind"] = "honest_unknown"
        elif any(k in str(v0.get("stop_reason") or "") for k in ("体力", "截断")):
            zero["kind"] = "process_cut"
        else:
            zero["kind"] = "unclassified"
    tension = {
        "threads": len(_l(vb.get("threads"))),
        "duels": len(_l(vb.get("duel_suspensions"))),
        "amps0": len(_l(v0.get("amps"))),
        "semantic": False,
        "kind": "none",
    }
    tension["semantic"] = bool(
        tension["threads"] or tension["duels"]
        or qtype in ("conflict", "decision")
        or str(_d(p.get("layer_scheduler")).get("qtype") or "") in ("conflict", "decision"))
    tension["kind"] = ("semantic_tension" if tension["semantic"]
                       else ("structural_only" if tension["amps0"] else "none"))
    decision = {
        "decision": bool(str(ac.get("decision") or "").strip()),
        "actions": len(_l(ac.get("actions"))),
        "residual": len(_l(ac.get("residual_risks"))),
        "all_entered": bool(ac),
    }
    return {
        "schema": "dgtf.semantic_state.v0",
        "qtype": qtype,
        "zero": zero,
        "tension": tension,
        "decision": decision,
        "need_both": bool(tension["semantic"]),
        "need_all": bool(decision["decision"] or decision["actions"]
                         or qtype in ("decision",)),
        "note": "语义读数；不直接作为生产 skip 依据",
    }

