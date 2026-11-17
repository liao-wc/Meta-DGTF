# -*- coding: utf-8 -*-
"""目标导向动作选择：探索与重复都只服务终局。"""
import math
from typing import Any


def choose_goal_action(stats: dict, history: list[str], progress: int,
                       actions: list[str], c: float = 0.55) -> str:
    # 有进展：重复上一动作（重复收益可能大于探索）
    if progress > 0 and history:
        return history[-1]
    best = actions[0]
    best_score = -1.0
    total = sum(n for _, n in stats.values()) + 2
    for a in actions:
        w, n = stats.get(a, (0, 0))
        mean = (w + 1.0) / (n + 2.0)
        bonus = c * math.sqrt(math.log(total) / (n + 1.0))
        score = mean + bonus
        if score > best_score:
            best_score, best = score, a
    return best
