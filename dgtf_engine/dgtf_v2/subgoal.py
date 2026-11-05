# -*- coding: utf-8 -*-
"""从总问题/子问题文本推断 oracle 需求类型（可观测子目标信号）。"""
from typing import Any


def infer_subgoal(question: str, state: dict | None = None) -> dict[str, Any]:
    q = str(question or "")
    st = state or {}
    if any(k in q for k in ("为什么", "原因", "机制", "如何影响", "关系", "为何")):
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
