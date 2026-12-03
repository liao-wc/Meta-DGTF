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
    st = g.get("state") or {}
    unknown_n = _num(st.get("unknown_n"), 0.0)
    tension = _num(st.get("threads_both"), 0.0)
    amps0 = _num(st.get("amps0"), 0.0)
    answers1 = _num(st.get("answers1"), 0.0)
    residual = _num(st.get("residual_all"), 0.0)
    # 状态推断主需求 → 路线类别；这是“深探索”的显式状态映射。
    if tension > 0 or residual > 0 or unfinished:
        inferred = "dialectic"
    elif unknown_n > 0 and answers1 <= 1:
        inferred = "descend"
    elif answers1 > 0 and not has_ans:
        inferred = "ascend"
    elif cov >= 0.75 and not thesis:
        inferred = "dialectic"
    else:
        inferred = "explore"
    try:
        from dgtf_engine.sa.v2_port.subgoal import infer_from_pack as _isg
        _sg = _isg(pack)
        _family = str(_sg.get("route_family") or "")
    except Exception:  # noqa: BLE001
        _family = ""
    counts = {}
    for h in history:
        r = str(h.get("route") or "")
        counts[r] = counts.get(r, 0) + 1
    out = []
    for c in candidates:
        r = str(c.get("route") or "")
        s = 1.0
        if _family and r.startswith(_family):
            s += 2.5
        if inferred == "descend" and r in ("descend", "dialectic_descend"):
            s += 4.0
        elif inferred == "ascend" and r in ("ascend", "dialectic_ascend"):
            s += 4.0
        elif inferred == "dialectic" and r.startswith("dialectic"):
            s += 4.0
        elif inferred == "explore":
            s += 1.0 if counts.get(r, 0) == 0 else 0.0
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
        # 深层状态信号：未判定/张力/阴面证据/阳面候选/剩余风险
        if unknown_n > 0 or amps0 > 0:
            if r in ("descend", "dialectic_descend"):
                s += 1.2 * (1.0 + min(unknown_n, 3.0) / 3.0)
        if tension > 0 or residual > 0:
            if r.startswith("dialectic"):
                s += 1.0 + min(tension + residual, 4.0) / 4.0
        if answers1 > 0 and r in ("ascend", "dialectic_ascend"):
            s += 1.0
        # 历史失败过的路线轻微降权；深度状态仍可压过
        s -= 0.25 * counts.get(r, 0)
        # 重复惩罚（状态仍可压过）
        s -= 0.8 * counts.get(r, 0)
        out.append({"route": r, "score": round(s, 3), "candidate": c})
    return sorted(out, key=lambda x: x["score"], reverse=True)


def select_next_route(pack: dict, history: list[dict], candidates: list[dict]) -> dict | None:
    ranked = score_routes(pack, history, candidates)
    return ranked[0]["candidate"] if ranked else None


def select_dgtf_oracle_fused(pack: dict, history: list[dict],
                             candidates: list[dict]) -> dict | None:
    try:
        from dgtf_engine.sa.v2_port.dgtf_oracle import DGTFOracle
        ch = DGTFOracle().choose_fused_with_probe(pack, candidates)
        for c in candidates:
            if c.get("route") == ch.get("route"):
                return {**c, "oracle_family": ch.get("family"),
                        "oracle_action": ch.get("action"),
                        "oracle_probe": ch.get("probe") or {}}
    except Exception:  # noqa: BLE001
        pass
    return candidates[0] if candidates else None


def select_dgtf_oracle(pack: dict, history: list[dict],
                       candidates: list[dict]) -> dict | None:
    """把 dgtf_oracle 当作可选路线策略。"""
    try:
        from dgtf_engine.sa.v2_port.dgtf_oracle import DGTFOracle
        ch = DGTFOracle().choose(pack, candidates)
        for c in candidates:
            if c.get("route") == ch.get("route"):
                return {**c, "oracle_family": ch.get("family")}
    except Exception:  # noqa: BLE001
        pass
    return candidates[0] if candidates else None


def select_confident_portfolio(pack: dict, history: list[dict],
                               candidates: list[dict]) -> dict | None:
    """强信号才用信号路线；弱信号下选“最少尝试 + 信号序”。"""
    if not candidates:
        return None
    g = (pack.get("layer_scheduler") or {})
    st = g.get("state") or {}
    vals = sorted([_num(st.get("unknown_n")), _num(st.get("threads_both")),
                   _num(st.get("answers1"))], reverse=True)
    ranked = score_routes(pack, history, candidates)
    order = {x["route"]: i for i, x in enumerate(ranked)}
    counts = {}
    for h in history:
        r = str(h.get("route") or "")
        counts[r] = counts.get(r, 0) + 1
    if not history and vals and vals[0] >= 2 and vals[1] <= 1:
        return ranked[0]["candidate"] if ranked else candidates[0]
    return min(candidates, key=lambda c: (counts.get(str(c.get("route") or ""), 0),
                                          order.get(str(c.get("route") or ""), 99)))
