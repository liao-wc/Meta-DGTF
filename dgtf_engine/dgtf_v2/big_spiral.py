# -*- coding: utf-8 -*-
"""自动大螺旋外层循环（纯函数）。

一次运行 = 一条路线尝试；checkpoint 不停止。
继续换路线，直到 solve/converged 或达到 max_attempts。
"""
from typing import Any, Iterable


def run_big_spiral(attempts: Iterable[dict], max_attempts: int = 4) -> dict[str, Any]:
    max_attempts = max(1, int(max_attempts or 1))
    tried = []
    for i, a in enumerate(list(attempts or [])[:max_attempts], 1):
        solved = bool(a.get("solved"))
        converged = bool(a.get("converged"))
        checkpoint = bool(a.get("checkpoint"))
        tried.append({"attempt": i, "route": a.get("route"),
                      "solved": solved, "converged": converged,
                      "checkpoint": checkpoint})
        if solved or converged:
            return {"schema": "dgtf.big_spiral_run.v1", "stop": True,
                    "attempts": i, "reason": "解决/收敛",
                    "tried": tried, "final": tried[-1]}
    return {"schema": "dgtf.big_spiral_run.v1", "stop": False,
            "attempts": len(tried), "reason": "达到外层尝试上限，仍未解决",
            "tried": tried, "final": tried[-1] if tried else None}
