# -*- coding: utf-8 -*-
"""收敛/解决/截断三态停止契约：终点只是检查点，截断不是路线失败。

停止：
1. problem_solved；
2. answer_ready + 契约 1.0 + 有答案；
3. answer_contract 1.0 + thesis converged + 有答案。

截断：
- paused / budget_hit 且未解决/收敛
→ stop=False, paused=True, action="resume"（不得换路线、不得误停）。
"""
from typing import Any


def decide_stop(answer_contract: dict | None, thesis_audit: dict | None,
                answer_text: str = "", answer_ready: bool = False,
                problem_solved: bool = False, route_end_reached: bool = False,
                paused: bool = False, budget_hit: bool = False,
                resume_available: bool = True) -> dict:
    ac = answer_contract or {}
    th = thesis_audit or {}
    coverage = ac.get("coverage")
    conv = th.get("converged")
    has_answer = bool(str(answer_text or "").strip())
    solved = bool(problem_solved) or (bool(answer_ready) and has_answer
                                     and coverage == 1.0)
    converged = bool(conv) and coverage == 1.0 and has_answer
    _cut_signal = bool(paused or budget_hit) and not (solved or converged)
    # P6：已到终点、但无 ckpt 可续 → 不能 resume；按检查点放行换路。
    _p6 = bool(_cut_signal and route_end_reached and not resume_available)
    cut = bool(_cut_signal and not _p6)
    if solved:
        reason = "问题已解决"
    elif converged:
        reason = "命题收敛且回答契约完整"
    elif _p6:
        reason = "已到终点但契约未完成，预算截断且无快照；按检查点换路"
    elif cut:
        reason = "预算截断，路线尚未走完；应 resume 原路线"
    elif route_end_reached:
        reason = "仅到路线终点，未收敛/未解决"
    else:
        reason = "尚未到终点，继续"
    return {
        "schema": "dgtf.solve_decision.v1",
        "stop": bool(solved or converged),
        "solve_stop": solved,
        "converge_stop": converged,
        "paused": cut,
        "p6_no_ckpt_checkpoint": _p6,
        "budget_hit": bool(budget_hit),
        "action": "resume" if cut else ("stop" if (solved or converged) else "continue"),
        "checkpoint_only": bool(route_end_reached and not (solved or converged) and not cut),
        "route_end_reached": bool(route_end_reached),
        "answer_contract_coverage": coverage,
        "thesis_converged": bool(conv),
        "has_answer": has_answer,
        "reason": reason,
        "note": "到终点不是硬停；截断应恢复原路线；只有解决或收敛才停",
    }
