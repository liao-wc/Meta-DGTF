# -*- coding: utf-8 -*-
"""质量/就绪/人类权威的统一定义（机器可读）。"""
from __future__ import annotations

SCHEMA = "dgtf.quality_definition.v1"
ANSWER_QUALITY = {
    "verified": {"scope": "fact: official evidence answered; non-fact: four-layer process contract + nonempty answer",
                 "not_meaning": "not universal truth"},
    "needs_evidence": {"scope": "fact_card answered but no official evidence or hard gaps",
                       "not_meaning": "not verified"},
    "unverified": {"scope": "fact_card not answered, process not met, or stop-point fallback",
                   "not_meaning": "not empty/unusable"},
}
READINESS = {
    "raw_answer_ready": "internal raw answer gate before process/quality tightening",
    "process_ready": "four-layer process standard, or endpoint standard for ascend/descend",
    "answer_ready": "external release-ready gate: raw + process + quality + display + truncation + contract + hygiene",
    "human_ready": "post-sign human authority: solved -> true; partial/unsolved/rejected -> false",
}
HUMAN_EFFECTIVE = {
    "solved": {"human_quality": "human_verified", "human_ready": True},
    "partial": {"human_quality": "human_partial", "human_ready": False},
    "unsolved": {"human_quality": "human_unsolved", "human_ready": False},
    "rejected": {"human_quality": "human_rejected", "human_ready": False},
}


def definition() -> dict:
    return {"schema": SCHEMA,
            "answer_quality": ANSWER_QUALITY,
            "readiness": READINESS,
            "human_effective": HUMAN_EFFECTIVE,
            "profile_expectations": {
                "direct_answer_with_boundary": "simple factual/comparison/coding/math: direct answer + boundary, no forced four-layer integration wording",
                "direct_answer_with_risk": "simple/medium direct answer: answer + residual risk",
                "full_process_contract": "complex/decision/design/planning/evaluation/diagnosis: integration + tension + residual risk + falsifier",
            },
            "invariant": [
                "answer_ready=false does not mean answer empty",
                "unverified does not mean unusable",
                "machine fields are not rewritten by human signoff",
                "human signoff is the highest authority",
                "verified for non-fact means process contract, not factual truth",
            ]}


def human_effective(label: str) -> dict:
    return dict(HUMAN_EFFECTIVE.get(str(label), {"human_quality": "human_signed", "human_ready": False}))


def audit_answer(profile: dict, text: str, policy: str = "dialectic") -> dict:
    """按任务画像选择回答契约；简单直答题不强制四层整合语。"""
    prof = profile if isinstance(profile, dict) else {}
    expectation = str(prof.get("quality_expectation") or "")
    txt = str(text or "").strip()
    if expectation == "direct_answer_with_boundary":
        direct = len(txt) >= 20
        boundary = any(k in txt for k in (
            "边界", "不确定", "例外", "风险", "证伪", "局限", "注意", "区别",
            "责任", "条件", "不等于", "不能保证"))
        groups = {
            "直接回答": {"ok": bool(direct), "hit": "answer" if direct else "",
                        "keywords": ["非空回答"]},
            "边界/不确定性": {"ok": bool(boundary), "hit": "boundary" if boundary else "",
                             "keywords": ["边界", "不确定", "例外", "风险", "证伪", "局限"]},
        }
        missing = [k for k, v in groups.items() if not v["ok"]]
        cov = round(1 - len(missing) / 2.0, 4)
        return {"schema": "dgtf.answer_contract_audit.v1",
                "policy": policy, "profile": "direct_answer_with_boundary",
                "groups": groups, "coverage": cov, "missing": missing,
                "checked_chars": len(txt),
                "note": "画像契约审计：简单直答题只要求直接回答+边界；不证明真实/正确"}
    from dgtf_v2.visit_contract import audit_answer_text
    return audit_answer_text(policy, txt)
