# -*- coding: utf-8 -*-
"""路线选择的上下文 bandit：按“当前缺什么”学习条件成功率。"""
import math
from typing import Any


def context_of(pack: dict) -> str:
    g = pack.get("layer_scheduler") or {}
    st = g.get("state") or {}
    goal = g.get("goal") or {}
    ac = pack.get("route_answer_audit") or {}
    th = pack.get("thesis_audit") or {}
    cov = float(ac.get("coverage") or 0)
    if (pack.get("small_spiral_audit") or {}).get("has_unfinished"):
        return "unfinished"
    if float(st.get("threads_both") or 0) > 0 or float(st.get("residual_all") or 0) > 0:
        return "tension"
    if float(st.get("unknown_n") or 0) > 0:
        return "unknown"
    if not goal.get("reached_end"):
        return "incomplete"
    if cov < 1.0 or not th.get("converged"):
        return "not_thesis"
    return "explore"


class RouteBandit:
    def __init__(self, candidates: list[dict], c: float = 0.9):
        self.candidates = list(candidates)
        self.c = float(c)
        self.stats: dict[str, dict[str, list[float]]] = {}
        self.total = 0

    def _ctx(self, ctx: str) -> dict[str, list[float]]:
        return self.stats.setdefault(ctx, {c["route"]: [0.0, 0.0]
                                            for c in self.candidates})

    def select(self, pack: dict) -> dict[str, Any]:
        ctx = context_of(pack)
        st = self._ctx(ctx)
        best = None
        best_score = -1e9
        for c in self.candidates:
            r = c["route"]
            w, n = st[r]
            mean = w / n if n else 0.0
            bonus = self.c * math.sqrt(math.log(self.total + 1.0) / (n + 1.0))
            score = mean + bonus
            if score > best_score:
                best_score, best = score, {"route": r, "context": ctx,
                                           "ucb": round(score, 4),
                                           "candidate": c}
        return best

    def update(self, ctx: str, route: str, success: bool) -> None:
        st = self._ctx(ctx)
        if route in st:
            st[route][0] += 1.0 if success else 0.0
            st[route][1] += 1.0
        self.total += 1
