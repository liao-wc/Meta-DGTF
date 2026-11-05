# -*- coding: utf-8 -*-
"""策略层动态平衡：不固定一种策略，按状态在策略间跳转。

oracle 标签来自问题/子目标；真实运行只有观测与结果反馈。
meta 层用结果反馈（推进/收敛）在策略间选择，探索/重复都是候选。
"""
import math
from typing import Any

ACTIONS = ("descend", "ascend", "dialectic_descend", "dialectic_ascend")
STRATEGIES = ("coverage", "repeat", "fixed", "signal", "progress", "subgoal")


class MetaStrategy:
    def __init__(self, c: float = 0.6):
        self.c = float(c)
        self.stats: dict[str, dict[str, list[float]]] = {}

    def _st(self, ctx: str) -> dict[str, list[float]]:
        return self.stats.setdefault(ctx, {s: [0.0, 0.0] for s in STRATEGIES})

    def select_strategy(self, ctx: str) -> str:
        st = self._st(ctx)
        total = sum(n for _, n in st.values()) + 1
        best, bs = STRATEGIES[0], -1e9
        for s in STRATEGIES:
            w, n = st[s]
            mean = (w + 1.0) / (n + 2.0)
            bonus = self.c * math.sqrt(math.log(total) / (n + 1.0))
            score = mean + bonus
            if score > bs:
                bs, best = score, s
        return best

    def update(self, ctx: str, strategy: str, reward: float) -> None:
        st = self._st(ctx)
        st[strategy][0] += float(reward)
        st[strategy][1] += 1.0


def strategy_action(strategy: str, state: dict, history: list[str],
                    stats: dict, progress: int) -> str:
    if strategy == "coverage":
        return next((a for a in ACTIONS if a not in history), ACTIONS[len(history) % 4])
    if strategy == "repeat":
        return history[-1] if history else ACTIONS[0]
    if strategy == "fixed":
        return ACTIONS[len(history) % 4]
    if strategy == "signal":
        if state.get("tension", 0) > 0:
            return "dialectic_descend"
        if state.get("unknown", 0) > 0:
            return "descend"
        if state.get("answers", 0) > 0:
            return "ascend"
        return "dialectic_descend"
    if strategy == "subgoal":
        h = str((state or {}).get("hint") or "")
        if h == "unknown":
            return "descend"
        if h == "construct":
            return "ascend"
        return "dialectic_descend"
    # progress: 有进展重复；无进展按推进概率选择
    if progress > 0 and history:
        return history[-1]
    best, bs = ACTIONS[0], -1.0
    total = sum(n for _, n in stats.values()) + 2
    for a in ACTIONS:
        w, n = stats.get(a, (0, 0))
        score = (w + 1.0) / (n + 2.0) + 0.5 * math.sqrt(math.log(total) / (n + 1.0))
        if score > bs:
            bs, best = score, a
    return best
