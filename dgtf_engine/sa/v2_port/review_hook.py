# -*- coding: utf-8 -*-
"""Gray switch for wiring final review into the V2 main chain."""
import os

from .final_review import review_and_repair

ENV = "DGTF_MAINCHAIN_REVIEW"


def mainchain_review_enabled() -> bool:
    return str(os.environ.get(ENV, "0")).strip().lower() in ("1", "on", "true", "yes")


def maybe_review(question: str, answer: str, review_fn=None, repair_fn=None,
                 max_repairs: int = 2) -> dict:
    """Run review only when the gray switch is on and a reviewer is provided."""
    if not mainchain_review_enabled():
        return {"enabled": False, "ok": False, "answer": str(answer or ""),
                "review_repairs": 0, "reviews": [], "repairs": [],
                "reason": "disabled"}
    if review_fn is None:
        return {"enabled": True, "ok": False, "answer": str(answer or ""),
                "review_repairs": 0, "reviews": [], "repairs": [],
                "reason": "no_review_fn"}
    out = review_and_repair(question, answer, review_fn, repair_fn,
                            max_repairs=max_repairs)
    out["enabled"] = True
    out["reason"] = "reviewed"
    return out
