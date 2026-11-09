# -*- coding: utf-8 -*-
"""整体命题收敛审计：只查文本结构，不判断命题真假。"""
from typing import Any

THESIS = ("命题", "判断", "关系是", "关系为", "互为", "可判定为",
          "当前最佳假设", "我认为", "本文认为", "整体上", "可表述为", "相位")
BOUNDARY = ("边界", "适用", "不能判定", "未判定", "只到", "不适用", "限制")
FALSIFIER = ("证伪", "反例", "推翻", "被否证")
RESIDUAL = ("残余", "风险", "未交代", "不确定")


def _has(text: str, words) -> str:
    s = str(text or "")
    for w in words:
        if w in s:
            return w
    return ""


def audit_thesis(text: str, question: str = "") -> dict[str, Any]:
    s = str(text or "")
    first = s[:600]
    groups = {
        "overall_thesis": {"ok": bool(_has(first, THESIS)), "hit": _has(first, THESIS)},
        "boundary": {"ok": bool(_has(s, BOUNDARY)), "hit": _has(s, BOUNDARY)},
        "falsifier": {"ok": bool(_has(s, FALSIFIER)), "hit": _has(s, FALSIFIER)},
        "residual": {"ok": bool(_has(s, RESIDUAL)), "hit": _has(s, RESIDUAL)},
    }
    missing = [k for k, v in groups.items() if not v["ok"]]
    coverage = (4 - len(missing)) / 4
    return {
        "schema": "dgtf.thesis_audit.v1",
        "question": str(question or ""),
        "groups": groups,
        "missing": missing,
        "coverage": round(coverage, 3),
        "converged": not missing,
        "checked_chars": len(s),
        "note": "只审计是否给出整体命题及边界/证伪/残余；不证明命题真实",
    }
