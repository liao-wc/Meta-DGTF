# -*- coding: utf-8 -*-
"""逐层实时 solve gate：任意层完成后判断是否已解决，命中即停。"""
from __future__ import annotations
from typing import Any


def evaluate(result: dict, policy: str = "dialectic", allow_llm: bool = True,
             strict: bool = True) -> dict:
    """返回 {solved, answer, coverage, thesis_converged, reason, answer_summary}。

    allow_llm=True 时才在层间生成答案；测试/关闭时只用已有答案。
    """
    r = result if isinstance(result, dict) else {}
    asum = r.get("answer_summary") if isinstance(r.get("answer_summary"), dict) else {}
    ans = str(asum.get("answer") or "").strip()
    synth = {"ok": False, "skipped": "no_llm"}
    if not ans and allow_llm:
        try:
            from dgtf_super_agent.src.dgtf_v2_port.answer_at_stop import synthesize
            synth = synthesize(r)
            asum = r.get("answer_summary") if isinstance(r.get("answer_summary"), dict) else {}
            ans = str(asum.get("answer") or "").strip()
        except Exception as e:  # noqa: BLE001
            return {"solved": False, "answer": "", "coverage": 0.0,
                    "thesis_converged": False,
                    "reason": "synthesize_error:" + str(e)[:160]}
    if not ans:
        return {"solved": False, "answer": "", "coverage": 0.0,
                "thesis_converged": False, "reason": "empty_answer"}
    # 停止点答案的契约字段在 answer_contract 中；审计文本需把它们显式编入，
    # 否则只审 answer 正文会永远 coverage=0。
    _c = asum.get("answer_contract") if isinstance(asum.get("answer_contract"), dict) else {}
    _audit_text = ans
    _parts = []
    if _c.get("tension"):
        _parts.append("保留的张力/未判定：" + str(_c["tension"]))
    if _c.get("residual_risk"):
        _parts.append("残余风险：" + str(_c["residual_risk"]))
    if _c.get("falsifier"):
        _parts.append("证伪条件：" + str(_c["falsifier"]))
    if _parts:
        _audit_text = "整合后的回答：" + ans + "\n" + "\n".join(_parts)
    try:
        from dgtf_super_agent.src.dgtf_v2_port.visit_contract import audit_answer_text
        audit = audit_answer_text(policy, _audit_text)
        cov = float(audit.get("coverage") or 0.0)
    except Exception as e:  # noqa: BLE001
        return {"solved": False, "answer": ans, "coverage": 0.0,
                "thesis_converged": False, "reason": "audit_error:" + str(e)[:160]}
    conv = False
    th = {}
    try:
        from dgtf_super_agent.src.dgtf_v2_port.thesis_contract import audit_thesis
        th = audit_thesis(ans, str(r.get("question") or ""))
        conv = bool(th.get("converged"))
    except Exception:  # noqa: BLE001
        conv = False
    _contract_complete = bool(_c.get("tension") and _c.get("residual_risk")
                             and _c.get("falsifier"))
    solved = bool(cov >= 1.0 and (len(ans) >= 40 or _contract_complete)
                  and (conv or not strict))
    return {"solved": solved, "answer": ans, "coverage": cov,
            "thesis_converged": conv, "thesis_audit": th,
            "reason": "solved_at_layer" if solved else "not_solved_yet",
            "contract": asum.get("answer_contract") or {},
            "answer_summary": asum,
            "synthesize": synth}


def restore_early_answer(result: dict) -> bool:
    """保存前恢复 early_solve 答案，避免被停止点答案/契约修复覆盖。"""
    if not isinstance(result, dict) or not result.get("early_solved"):
        return False
    ea = result.get("early_answer")
    if not isinstance(ea, dict):
        return False
    asum = ea.get("answer_summary") if isinstance(ea.get("answer_summary"), dict) else {}
    if not str(asum.get("answer") or "").strip():
        return False
    result["answer_summary"] = dict(asum)
    result["answer_summary"]["answer_source"] = "early_solve"
    result["answer_summary"]["answer_status"] = "early_solved_unverified"
    result["answer_source"] = "early_solve"
    result["answer_status"] = "early_solved_unverified"
    result["answer_contract"] = ea.get("answer_contract") or asum.get("answer_contract") or {}
    q = result.setdefault("quality", {})
    if isinstance(q, dict):
        q["answer_summary"] = dict(result["answer_summary"])
        q["answer_source"] = "early_solve"
        q["answer_status"] = "early_solved_unverified"
        q["answer_contract"] = result["answer_contract"]
        q["answer_ready"] = False
        q["answer_quality"] = "unverified"
        q["answer_ready_reason"] = str(asum.get("answer_ready_reason") or "")
    return True
