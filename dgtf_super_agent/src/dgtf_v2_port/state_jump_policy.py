# -*- coding: utf-8 -*-
"""状态驱动层跳策略：信号评分 + 未访问层探索。"""
from typing import Any

LAYERS = ("0", "1", "both", "all")


def infer_need(state: dict) -> str:
    if float(state.get("tension") or 0) > 0:
        return "both"
    if float(state.get("unknown") or 0) > 0:
        return "0"
    if float(state.get("answers") or 0) > 0:
        return "1"
    return "all"


def choose_layer(state: dict, visited: list[str] | None = None) -> dict[str, Any]:
    visited = list(visited or [])
    inf = infer_need(state)
    scores = {}
    for l in LAYERS:
        s = 1.0
        if l == inf:
            s += 3.0
        if l not in visited:
            s += 6.0  # 未访问层强探索：保证不遗漏，同时信号仍决定优先序
        if float(state.get("residual") or 0) > 0 and l == "all":
            s += 1.5
        if float(state.get("unknown") or 0) >= 2 and l == "0":
            s += 1.5
        if float(state.get("answers") or 0) >= 2 and l == "1":
            s += 1.5
        s -= 0.3 * visited.count(l)
        scores[l] = round(s, 3)
    best = max(scores, key=scores.get)
    return {"schema": "dgtf.state_jump_policy.v1", "layer": best,
            "inferred_need": inf, "scores": scores}
