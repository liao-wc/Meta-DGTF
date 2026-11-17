# -*- coding: utf-8 -*-
"""Review/repair loop extracted from the old v2_mainchain.

Reusable rules:
- explicit negative verdicts block; positive reviews often contain 未发现/未明确
- bounded repair attempts with before/after chars and delta
- empty/identical repair never counts as a repair
"""
from __future__ import annotations

NEGATIVE_MARKERS = (
    "复核未通过", "不通过", "未通过", "任务未完成", "未完成关键",
    "存在关键遗漏", "关键步骤缺失", "答案不完整", "答案截断",
    "建议阻断", "不建议通过", "复核失败",
)
POSITIVE_MARKERS = (
    "复核通过", "任务已完成", "任务完成", "整体任务完成",
    "未发现关键步骤遗漏", "未发现遗漏", "不需要修复", "无需修复",
    "可以交付", "通过复核",
)


def review_is_negative(text: str) -> bool:
    raw = str(text or "")
    if any(p in raw for p in POSITIVE_MARKERS):
        return False
    return any(n in raw for n in NEGATIVE_MARKERS)


def review_and_repair(answer: str, review_fn=None, repair_fn=None,
                      max_repairs: int = 2, emit=None) -> dict:
    """Bounded review/repair; returns the final answer and a full record."""
    current = str(answer or "")
    reviews = []
    repairs = []
    deltas = []
    negative = False
    if review_fn is None:
        return {"answer": current, "reviews": [], "repairs": [],
                "review_repairs": 0, "repair_deltas": [], "negative": False}
    for attempt in range(max(0, int(max_repairs)) + 1):
        try:
            review = str(review_fn(current) or "").strip()
        except Exception as exc:  # noqa: BLE001
            review = ""
            row = {"attempt": attempt, "review": "",
                   "negative": False,
                   "error": "%s: %s" % (type(exc).__name__, str(exc)[:160])}
            reviews.append(row)
            if emit:
                try:
                    emit({"type": "review_error", **row})
                except Exception:
                    pass
            break
        negative = review_is_negative(review)
        row = {"attempt": attempt, "review": review[:4000],
               "negative": bool(negative)}
        reviews.append(row)
        if emit:
            try:
                emit({"type": "review", **row})
            except Exception:
                pass
        if not review or not negative or attempt >= int(max_repairs) or repair_fn is None:
            break
        before = len(current)
        try:
            revised = str(repair_fn(current, review) or "").strip()
        except Exception as exc:  # noqa: BLE001
            if emit:
                try:
                    emit({"type": "repair_error",
                          "error": "%s: %s" % (type(exc).__name__,
                                               str(exc)[:160])})
                except Exception:
                    pass
            break
        if not revised or revised == current:
            break
        current = revised
        delta = len(current) - before
        deltas.append(delta)
        repair = {"attempt": attempt + 1, "before_chars": before,
                  "chars": len(current), "delta": delta}
        repairs.append(repair)
        if emit:
            try:
                emit({"type": "repair", **repair})
            except Exception:
                pass
    return {"answer": current, "reviews": reviews, "repairs": repairs,
            "review_repairs": len(repairs), "repair_deltas": deltas,
            "negative": bool(negative)}
