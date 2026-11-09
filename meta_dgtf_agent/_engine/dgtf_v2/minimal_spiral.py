# -*- coding: utf-8 -*-
"""小螺旋最少圈数策略（纯函数）。

每圈给出边际新增/是否达标；达到最小增益阈值或连续无增益即停，
避免固定跑满 3 圈，同时保留未完成标记。
"""
from typing import Any, Iterable


def choose_rounds(gains: Iterable[float], max_rounds: int = 3,
                  min_gain: float = 0.10, patience: int = 1) -> dict[str, Any]:
    gs = [float(x) for x in (gains or [])][:max(1, int(max_rounds))]
    if not gs:
        return {"schema": "dgtf.minimal_spiral.v1", "rounds": 1,
                "stop": True, "reason": "无进展数据，最小一圈",
                "unfinished": True}
    idle = 0
    for r, g in enumerate(gs, 1):
        if g <= min_gain:
            idle += 1
        else:
            idle = 0
        if idle >= max(1, int(patience)):
            return {"schema": "dgtf.minimal_spiral.v1", "rounds": r,
                    "stop": True, "reason": "边际增益不足，提前停",
                    "gain": g, "unfinished": r < len(gs)}
    return {"schema": "dgtf.minimal_spiral.v1", "rounds": len(gs),
            "stop": True, "reason": "达到可用圈数",
            "gain": gs[-1], "unfinished": False}


def decide_from_round_log(round_log, max_rounds: int = 3,
                         min_gain: float = 0.10) -> dict[str, Any]:
    """引擎逐圈日志 → 最少圈数决策（opt-in，不默认改行为）。"""
    gains = []
    for row in (round_log or []):
        a = float(row.get("new_amps", 0) or 0)
        b = float(row.get("new_threads", 0) or 0)
        gains.append((a + b) / max(1.0, 1.0 + a + b))
    return choose_rounds(gains, max_rounds=max_rounds, min_gain=min_gain)


def plan_spiral(done_round: int, max_rounds: int = 3,
                min_gain: float = 0.10) -> dict[str, Any]:
    """按“目标完成轮次”生成最小计划；只用于仿真/设计。"""
    rd = max(1, int(done_round or 1))
    if rd <= max_rounds:
        return {"schema": "dgtf.minimal_spiral_plan.v1", "rounds": rd,
                "stop": True, "reason": "目标完成", "unfinished": False}
    return {"schema": "dgtf.minimal_spiral_plan.v1", "rounds": max_rounds,
            "stop": True, "reason": "达到上限仍未完成", "unfinished": True}
