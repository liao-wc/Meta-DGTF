# -*- coding: utf-8 -*-
"""V2 main-chain final review/repair orchestration.

Pure orchestration: review_fn(answer) -> str, repair_fn(answer, review) -> str.
The caller decides which LLM/engine performs each step.
"""

NEGATIVE_MARKERS = (
    "复核未通过", "不通过", "未通过", "任务未完成", "未完成关键",
    "存在关键遗漏", "关键步骤缺失", "答案不完整", "答案截断",
    "建议阻断", "不建议通过", "复核失败",
)

POSITIVE_MARKERS = (
    "复核通过", "任务已完成", "任务完成", "整体任务完成", "未发现关键步骤遗漏",
    "未发现遗漏", "不需要修复", "无需修复", "可以交付", "通过复核",
)


def is_negative(text: str) -> bool:
    raw = str(text or "")
    if any(p in raw for p in POSITIVE_MARKERS):
        return False
    return any(n in raw for n in NEGATIVE_MARKERS)


def review_and_repair(question: str, answer: str, review_fn, repair_fn=None,
                      max_repairs: int = 2) -> dict:
    """Run review/repair loop. Returns answer, review, deltas, events."""
    current = str(answer or "")
    reviews = []
    repairs = []
    deltas = []
    limit = max(0, int(max_repairs))
    for attempt in range(limit + 1):
        review = str(review_fn(current) or "").strip()
        if not review:
            reviews.append({"attempt": attempt, "review": "", "negative": False})
            break
        negative = is_negative(review)
        reviews.append({"attempt": attempt, "review": review, "negative": negative})
        if not negative or attempt >= limit or repair_fn is None:
            break
        before = len(current)
        revised = str(repair_fn(current, review) or "").strip()
        if not revised or revised == current:
            break
        current = revised
        delta = len(current) - before
        deltas.append(delta)
        repairs.append({"attempt": attempt + 1, "review": review,
                        "before_chars": before, "chars": len(current),
                        "delta": delta})
    verdict = bool(reviews and reviews[-1].get("negative"))
    return {"schema": "dgtf.final_review.v1", "question": str(question or ""),
            "answer": current, "review": (reviews[-1].get("review") if reviews else ""),
            "negative": verdict, "reviews": reviews, "repairs": repairs,
            "review_repairs": len(repairs), "repair_deltas": deltas,
            "repair_delta_sum": sum(deltas),
            "ok": bool(reviews) and not verdict}
