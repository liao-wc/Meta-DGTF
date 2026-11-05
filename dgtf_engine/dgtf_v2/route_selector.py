# -*- coding: utf-8 -*-
"""按当前运行状态选下一条大螺旋路线；不是固定循环。"""
from typing import Any, Iterable


def _num(x, default=0.0):
    try:
        return float(x)
    except Exception:  # noqa: BLE001
        return default


def score_routes(pack: dict, history: list[dict], candidates: Iterable[dict]) -> list[dict]:
    q = pack.get("quality") or {}
    ac = pack.get("route_answer_audit") or {}
    th = pack.get("thesis_audit") or {}
    g = pack.get("layer_scheduler") or {}
    goal = g.get("goal") or {}
    cov = _num(ac.get("coverage"), 0.0)
    has_ans = bool(str((q.get("answer_summary") or {}).get("answer") or "").strip())
    thesis = bool(th.get("converged"))
    end = bool(goal.get("reached_end"))
    _sp = pack.get("small_spiral_audit") or {}
    unfinished = bool(_sp.get("has_unfinished"))
    counts = {}
    for h in history:
        r = str(h.get("route") or "")
        counts[r] = counts.get(r, 0) + 1
    out = []
    for c in candidates:
        r = str(c.get("route") or "")
        s = 1.0
        # 缺整合/命题：优先 dialectic
        if (not thesis or cov < 1.0) and r.startswith("dialectic"):
            s += 4.0 * (1.0 - cov) + (2.0 if not thesis else 0.0)
        # 有缺口/未判定：descend/0 或 ascend/1 补证据
        if not has_ans and r in ("ascend", "dialectic_descend", "dialectic_ascend"):
            s += 2.0
        if cov < 0.5 and r in ("descend", "ascend"):
            s += 1.5
        # 到终点但没收敛：优先 dialectic 整合
        if end and not thesis and r.startswith("dialectic"):
            s += 3.0
        # 未到终点：优先完成当前同路线，但不锁死
        if not end and r == str((history[-1] if history else {}).get("route") or ""):
            s += 2.0
        # 小螺旋未完成：优先整合(dialectic)，不要把 unfinished 当完成
        if unfinished:
            s += 2.0 if r.startswith("dialectic") else -0.5
        # 重复惩罚（状态仍可压过）
        s -= 0.8 * counts.get(r, 0)
        out.append({"route": r, "score": round(s, 3), "candidate": c})
    return sorted(out, key=lambda x: x["score"], reverse=True)


def select_next_route(pack: dict, history: list[dict], candidates: list[dict]) -> dict | None:
    ranked = score_routes(pack, history, candidates)
    return ranked[0]["candidate"] if ranked else None
