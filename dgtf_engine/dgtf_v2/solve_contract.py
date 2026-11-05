# -*- coding: utf-8 -*-
"""收敛/解决停止契约：终点只是检查点，不是硬停。

停止条件（满足任一）：
1. 回答契约覆盖 1.0 且整体命题 converged；
2. 答案就绪且问题已解决（problem_solved=True）。

仅到达路线终点：不停止，记为 checkpoint。
"""
from typing import Any


def decide_stop(answer_contract: dict | None, thesis_audit: dict | None,
                answer_text: str = "", answer_ready: bool = False,
                problem_solved: bool = False, route_end_reached: bool = False) -> dict:
    ac = answer_contract or {}
    th = thesis_audit or {}
    coverage = ac.get("coverage")
    conv = th.get("converged")
    has_answer = bool(str(answer_text or "").strip())
    solved = bool(problem_solved) or (bool(answer_ready) and has_answer
                                     and coverage == 1.0)
    converged = bool(conv) and coverage == 1.0 and has_answer
    stop = bool(solved or converged)
    reason = (
        "问题已解决" if solved else
        "命题收敛且回答契约完整" if converged else
        "仅到路线终点，未收敛/未解决" if route_end_reached else
        "尚未到终点，继续")
    return {
        "schema": "dgtf.solve_decision.v1",
        "stop": stop,
        "solve_stop": solved,
        "converge_stop": converged,
        "checkpoint_only": bool(route_end_reached and not stop),
        "route_end_reached": bool(route_end_reached),
        "answer_contract_coverage": coverage,
        "thesis_converged": bool(conv),
        "has_answer": has_answer,
        "reason": reason,
        "note": "到达路线终点不是硬停；只有解决或收敛才停",
    }
