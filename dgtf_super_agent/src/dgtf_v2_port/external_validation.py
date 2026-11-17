# -*- coding: utf-8 -*-
"""外部验证层：AI/规则自动验证，人类签署保留最高权。"""
from __future__ import annotations

AUTHORITY = ("human_signoff", "external_benchmark", "ai_dual_review", "deterministic_rubric")
ALLOWED = ("pass", "partial", "fail", "unverified")


def _d(v):
    return v if isinstance(v, dict) else {}


def deterministic(pack: dict) -> dict:
    p = _d(pack)
    ans = p.get("answer_summary") or p.get("standalone_answer") or p.get("answer")
    if isinstance(ans, dict):
        ans = ans.get("answer") or ans.get("content") or ans.get("text")
    text = str(ans or "")
    ev = len(_d(p.get("retrieval")).get("urls") or [])
    unc = bool(_d(p.get("quality")).get("answer_ready_reason"))
    try:
        from dgtf_super_agent.src.dgtf_v2_port.external_config import load as _cfg_load
        rules = _cfg_load().get("rules") or {}
    except Exception:  # noqa: BLE001
        rules = {}
    if rules.get("enabled") is False:
        return {"schema": "dgtf.external.deterministic.v1",
                "answer_present": bool(text.strip()), "answer_chars": len(text),
                "evidence_n": ev, "uncertainty_declared": unc,
                "enabled": False, "status": "skipped"}
    ok = True
    if rules.get("require_answer", True) and not text.strip(): ok = False
    if rules.get("require_evidence") and ev <= 0: ok = False
    if rules.get("require_uncertainty") and not unc: ok = False
    return {"schema": "dgtf.external.deterministic.v1",
            "answer_present": bool(text.strip()),
            "answer_chars": len(text),
            "evidence_n": ev,
            "uncertainty_declared": unc,
            "enabled": True,
            "status": "pass" if ok else "fail"}


def auto_validate(pack: dict, ai: dict | None = None,
                  human: dict | None = None) -> dict:
    det = deterministic(pack)
    ai = _d(ai); human = _d(human)
    ai_labels = [str(ai.get(k) or "") for k in ("dsh", "qwen")]
    ai_labels = [x for x in ai_labels if x in ("solved", "partial", "unsolved")]
    if human.get("signed") is True:
        status = str(human.get("label") or "unverified")
        authority = "human_signoff"
        human_required = False
    elif ai_labels:
        # 保守：任一评审 unsolved/partial 不标 pass
        status = ("pass" if all(x == "solved" for x in ai_labels)
                  else ("partial" if "unsolved" not in ai_labels else "fail"))
        authority = "ai_dual_review"
        human_required = True
    else:
        status = det["status"]
        authority = "deterministic_rubric"
        human_required = True
    return {"schema": "dgtf.external_validation.v1",
            "deterministic": det, "ai": ai, "human": human,
            "authority": authority, "human_signoff_required": human_required,
            "status": status,
            "note": "AI/规则结果不是真值；人类签署最高权"}
