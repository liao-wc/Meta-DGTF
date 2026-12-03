# -*- coding: utf-8 -*-
"""从总问题/子问题文本推断 oracle 需求类型（可观测子目标信号）。"""
from typing import Any


def infer_subgoal(question: str, state: dict | None = None) -> dict[str, Any]:
    q = str(question or "")
    st = state or {}
    if any(k in q for k in ("为什么", "原因", "机制", "如何影响", "关系", "为何",
                            "能否", "是否", "差异", "比较", "影响")):
        need = "integration"
    elif any(k in q for k in ("如何", "怎么", "怎样", "设计", "方案", "完成")):
        need = "construct"
    elif any(k in q for k in ("是什么", "定义", "含义", "谁", "何时")):
        need = "unknown"
    else:
        need = "integration"
    # 状态可覆盖文本：明确未判定优先 evidence
    if float(st.get("unknown_n") or 0) > 0 and float(st.get("threads_both") or 0) <= 0:
        need = "unknown"
    routes = {"unknown": "descend", "integration": "dialectic",
              "construct": "ascend", "complete": "dialectic"}
    return {"schema": "dgtf.subgoal_signal.v1", "need": need,
            "hint": need, "route_family": routes[need],
            "source": "question+state"}


def infer_from_pack(pack: dict) -> dict[str, Any]:
    """从真实子问题列表聚合 oracle 需求；没有子问题时回退问题文本。"""
    q = str((pack or {}).get("question") or "")
    pools = (pack or {}).get("pools") or {}
    votes: dict[str, float] = {}
    hints = []
    for _k, pool in pools.items():
        if not isinstance(pool, dict):
            continue
        for sq in (pool.get("sub_questions") or []):
            if not isinstance(sq, dict):
                continue
            txt = str(sq.get("question") or "")
            if not txt:
                continue
            h = infer_subgoal(txt).get("need")
            hints.append({"question": txt, "need": h})
            votes[h] = votes.get(h, 0.0) + float(sq.get("weight") or 1.0)
    if not votes:
        base = infer_subgoal(q)
        return {**base, "source": "question_fallback", "subgoals": []}
    need = max(votes, key=votes.get)
    routes = {"unknown": "descend", "integration": "dialectic",
              "construct": "ascend", "complete": "dialectic"}
    return {"schema": "dgtf.subgoal_signal.v1", "need": need,
            "hint": need, "route_family": routes[need],
            "vote_weights": votes, "subgoals": hints,
            "source": "sub_questions"}
