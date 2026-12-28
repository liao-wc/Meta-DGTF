# -*- coding: utf-8 -*-
"""答案直给修复：只对明确要求“只给/直接给最终答案”的题做格式归一。

不生成新事实；只从已生成答案中提取最终答案，保留原文供审计。
"""
from __future__ import annotations
import re

DIRECT_RE = re.compile(
    r"(只给|只需|只要|直接给|直接回答|无需解释|不要解释|简短回答|一句话|"
    r"最终数字|最终答案|最终结果|只输出|仅输出|"
    r"only (?:the )?(?:final|answer)|just (?:the )?(?:final|answer)|"
    r"answer only|final answer|how many|how much|what is|calculate|compute)",
    re.I)
NUM_HINT_RE = re.compile(
    r"(多少|几|计算|求|数字|数值|利润|总额|总量|结果|"
    r"how many|how much|what is|calculate|compute|number|total|profit)",
    re.I)
NUM_RE = re.compile(r"-?\d+(?:\.\d+)?")
CHOICE_RE = re.compile(r"(?:答案|选项|选择|正确项)\s*(?:是|为|[:：])?\s*\(?([ABCD])\)?", re.I)
CHOICE_HINT_RE = re.compile(r"(选项|选择|A\.|B\.|C\.|D\.|option|choice)", re.I)
CHOICE_RE = re.compile(r"(?:答案|选项|选择|正确项)\s*(?:是|为|[:：])?\s*\(?([ABCD])\)?", re.I)
CHOICE_HINT_RE = re.compile(r"(选项|选择|A\.|B\.|C\.|D\.|option|choice)", re.I)
EXPLICIT_RE = re.compile(
    r"(?:最终答案|最终结果|答案|结论|利润|结果|answer|final)\s*[:：=]\s*([^\n。；;]+)",
    re.I)

def wants_direct(question: str) -> bool:
    return bool(DIRECT_RE.search(str(question or "")))

def wants_numeric(question: str) -> bool:
    q = str(question or "")
    return bool(NUM_HINT_RE.search(q) or re.search(r"[0-9][+\-*/×÷=]", q))

def _clean_num(x: str) -> str:
    return str(x or "").replace(",", "").replace("$", "").replace("，", "").strip().rstrip("。；;")

def extract(question: str, answer: str) -> dict:
    q = str(question or ""); a = str(answer or "").strip()
    out = {"schema": "dgtf.answer_directness.v1", "applied": False,
           "wants_direct": wants_direct(q), "wants_numeric": wants_numeric(q),
           "original_chars": len(a), "direct_answer": a, "rule": "unchanged"}
    if not out["wants_direct"] or not a:
        return out
    if CHOICE_HINT_RE.search(q) and not out["wants_numeric"]:
        m = CHOICE_RE.search(a)
        if not m:
            m = re.search(r"(?:^|\n)\s*\(?([ABCD])\)?[\s\.、\):：]", a)
        if m:
            out.update({"applied": True, "direct_answer": m.group(1).upper(),
                        "rule": "choice_letter"})
            return out
    if CHOICE_HINT_RE.search(q) and not out["wants_numeric"]:
        m = CHOICE_RE.search(a)
        if not m:
            m = re.search(r"(?:^|\n)\s*\(?([ABCD])\)?[\s\.、\):：]", a)
        if m:
            out.update({"applied": True, "direct_answer": m.group(1).upper(),
                        "rule": "choice_letter"})
            return out
    if out["wants_numeric"]:
        if NUM_RE.fullmatch(_clean_num(a)):
            out.update({"applied": True, "direct_answer": _clean_num(a),
                        "rule": "already_short_numeric"})
            return out
        vals = [_clean_num(x) for x in NUM_RE.findall(a)]
        vals = [x for x in vals if x not in ("", "-", ".", "-.")]
        if vals:
            # 1) 答案以数字开头：这是最终答案（外部综合/直答常见）
            _head = re.match(r"^\s*(-?\d+(?:\.\d+)?)", a)
            if _head:
                out.update({"applied": True, "direct_answer": _clean_num(_head.group(1)),
                            "rule": "leading_numeric"})
                return out
            # 2) 显式“答案/结论/利润/结果 = 数”的最后一条
            chosen = vals[-1]
            for m in EXPLICIT_RE.finditer(a):
                nums = NUM_RE.findall(m.group(1))
                if nums:
                    chosen = _clean_num(nums[-1])
            out.update({"applied": True, "direct_answer": chosen,
                        "rule": "explicit_or_last_numeric"})
            return out
    if len(a) <= 80:
        return out
    # 非数值：取显式答案/结论的首句
    m = EXPLICIT_RE.search(a)
    if m:
        val = m.group(1).strip()
        val = re.split(r"[。\n]", val)[0].strip()
        if val:
            out.update({"applied": True, "direct_answer": val[:300],
                        "rule": "explicit_answer"})
            return out
    return out


def align_final(result: dict, at: str = "final_answer_frozen") -> dict:
    """答案冻结后按最终正文补算直给归一（修打包期 _ans0 为空导致漏跑）。

    ★ [V2.4.37] 打包期 extract(question, _ans0) 时答案可能尚未生成，
      真跑 20261228_040355 记下 original_chars=0 而最终正文 155 字；
      显式「只给最终数字/只给选项字母」的题也永远不会被归一。
    ★ 只对 wants_direct 且 applied 的题改答案正文（原文留 answer_full）；
      其余题只刷新读数，不改正文。已归一的短答案再次调用不变（幂等）。
    """
    if not isinstance(result, dict):
        return {}
    q = str(result.get("question") or "")
    asum = result.get("answer_summary")
    qd = result.get("quality")
    if not isinstance(asum, dict):
        asum = (qd.get("answer_summary")
                if isinstance(qd, dict)
                and isinstance(qd.get("answer_summary"), dict) else {})
    if not isinstance(asum, dict):
        asum = {}
    ans = str(asum.get("answer") or "")
    out = extract(q, ans)
    out["aligned_at"] = str(at or "final_answer_frozen")
    changed = False
    if out.get("applied") and out.get("wants_direct"):
        direct = str(out.get("direct_answer") or "").strip()
        if direct and direct != ans:
            result["answer_full"] = ans
            asum["answer"] = direct
            if (isinstance(qd, dict)
                    and isinstance(qd.get("answer_summary"), dict)
                    and qd.get("answer_summary") is not asum):
                qd["answer_summary"]["answer"] = direct
            changed = True
    out["changed_answer"] = changed
    result["answer_directness"] = out
    if isinstance(asum, dict):
        asum["answer_directness"] = dict(out)
    dt = result.get("decision_trace")
    if isinstance(dt, dict):
        dt["answer_directness"] = {
            "applied": bool(out.get("applied")),
            "rule": out.get("rule"),
            "original_chars": out.get("original_chars"),
            "direct_answer": out.get("direct_answer"),
        }
    return out
