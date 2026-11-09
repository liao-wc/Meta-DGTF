# -*- coding: utf-8 -*-
"""两层螺旋契约。

小螺旋：单层内的 0/1/both/all 多圈，只为解决该次访问的小问题/小目标。
- 小目标未完成 → 继续，最多 SMALL_MAX 圈；
- 小目标完成 → 立即停；
- 达到上限仍未完成 → 带 unfinished 返回大螺旋。

大螺旋：用户大问题/大目标 → 选路线 → 中途状态跳 → 路线终点只是检查点；
- checkpoint 不停止；
- 解决或命题收敛才真正停止。
"""
from typing import Any

SMALL_MAX = 3
BIG_ROUTE_CANDIDATES = ("descend", "ascend", "dialectic_descend", "dialectic_ascend")


def audit_small_spiral(views: dict | None) -> dict:
    """从 views 提取小螺旋 unfinished；供大螺旋选路使用。"""
    rows = {}
    unfinished = []
    for k, v in (views or {}).items():
        if not isinstance(v, dict):
            continue
        rr = int(v.get("rounds_run") or 0)
        cap = int(v.get("rounds_cap") or 0)
        stop = str(v.get("stop_reason") or "")
        unf = bool(cap and rr >= cap and "体力耗尽" in stop)
        rows[str(k)] = {"rounds": rr, "cap": cap, "unfinished": unf}
        if unf:
            unfinished.append(str(k))
    return {"schema": "dgtf.small_spiral_audit.v1",
            "layers": rows, "unfinished_layers": unfinished,
            "has_unfinished": bool(unfinished)}


def small_spiral_decision(layer: str, rounds: int, done: bool,
                          max_rounds: int = SMALL_MAX) -> dict[str, Any]:
    rounds = max(1, int(rounds or 1))
    max_rounds = max(1, int(max_rounds or SMALL_MAX))
    if done:
        return {"schema": "dgtf.small_spiral.v1", "layer": layer,
                "stop": True, "reason": "小目标完成", "rounds": rounds,
                "max_rounds": max_rounds, "unfinished": False}
    if rounds >= max_rounds:
        return {"schema": "dgtf.small_spiral.v1", "layer": layer,
                "stop": True, "reason": "达到小螺旋上限，未完成",
                "rounds": rounds, "max_rounds": max_rounds, "unfinished": True}
    return {"schema": "dgtf.small_spiral.v1", "layer": layer,
            "stop": False, "reason": "小目标未完成，继续小螺旋",
            "rounds": rounds, "max_rounds": max_rounds, "unfinished": False}


def big_spiral_decision(route: str, checkpoint_reached: bool,
                        solve_stop: bool, converged: bool,
                        attempted_routes: int = 1) -> dict[str, Any]:
    if solve_stop or converged:
        return {"schema": "dgtf.big_spiral.v1", "route": route,
                "stop": True, "reason": "大问题已解决/命题已收敛",
                "checkpoint_reached": bool(checkpoint_reached),
                "attempted_routes": int(attempted_routes)}
    if checkpoint_reached:
        return {"schema": "dgtf.big_spiral.v1", "route": route,
                "stop": False, "reason": "路线终点只是检查点，换路/继续大螺旋",
                "checkpoint_reached": True,
                "attempted_routes": int(attempted_routes)}
    return {"schema": "dgtf.big_spiral.v1", "route": route,
            "stop": False, "reason": "未到检查点，继续",
            "checkpoint_reached": False,
            "attempted_routes": int(attempted_routes)}
