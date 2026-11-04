# -*- coding: utf-8 -*-
"""按状态选择 0/1/both/all（设计层），再给出目标路线的执行前提。

核心原则（用户 2026-11-04 修正）：
- 四层不是固定全跑；由状态决定哪些层被真正需要；
- 先选“目标层”，再按引擎依赖补执行前提；
- 本地模型只是辅助，不改变选层原则。
"""
from __future__ import annotations

ORDER = ("0", "1", "both", "all")
PREREQ = {
    "0": [],
    "1": ["0"],          # 研究层拆解通常需要修行池；执行前提，不是“状态需要”
    "both": ["0", "1"],
    "all": ["0", "1", "both"],
}


def _infer_qtype(question: str) -> str:
    q = str(question or "")
    if any(k in q for k in ("是否必须", "二选一", "冲突", "矛盾", "张力", "对立")):
        return "conflict"
    if any(k in q for k in ("综合", "整合", "最终决策", "残余风险", "未解决", "部署决策")):
        return "decision"
    if any(k in q for k in ("什么是", "为什么", "如何理解", "多少", "哪一年", "是谁")):
        return "fact"
    if any(k in q for k in ("未知", "证据不足", "不确定", "留白", "边界")):
        return "boundary"
    return "open"


def select(question: str, state: dict | None = None) -> dict:
    s = dict(state or {})
    qtype = str(s.get("qtype") or _infer_qtype(question))
    # 状态事实：调用方可显式覆盖；否则按题型给保守默认
    unknown = bool(s.get("unknown", qtype in ("boundary", "open")))
    evidence = bool(s.get("evidence_ready", qtype == "fact"))
    tension = bool(s.get("tension", qtype == "conflict"))
    decision = bool(s.get("decision_needed", qtype == "decision"))
    integration = bool(s.get("integration_needed", decision or (tension and s.get("need_all", False))))

    selected = []
    why = {}
    # 0：有未知/留白/证据不足才需要；否则不强行展开
    if unknown or qtype in ("boundary", "open"):
        selected.append("0"); why["0"] = "未知/留白/证据不足"
    # 1：有可判定内容或需要事实/结构
    if evidence or qtype == "fact" or (not selected and not integration):
        selected.append("1"); why["1"] = "事实/结构可交付"
    # both：存在张力/冲突才需要，否则不硬造对撞
    if tension:
        selected.append("both"); why["both"] = "张力/冲突并存"
    # all：有明确整合/决策目标才需要
    if integration:
        selected.append("all"); why["all"] = "整体决策/整合目标"
    # 至少选一层
    if not selected:
        selected = ["0", "1"]; why = {"0": "兜底未知", "1": "兜底结构"}

    # 按依赖补执行前提，但不声称这些前提是“状态需要”
    exec_route = []
    for e in selected:
        for p in PREREQ[e]:
            if p not in exec_route:
                exec_route.append(p)
        if e not in exec_route:
            exec_route.append(e)
    exec_route = [e for e in ORDER if e in exec_route]

    return {"qtype": qtype,
            "state": {"unknown": unknown, "evidence_ready": evidence,
                      "tension": tension, "decision_needed": decision,
                      "integration_needed": integration},
            "selected_layers": selected,
            "why_layer": why,
            "execution_route": exec_route,
            "prereq_added": [e for e in exec_route if e not in selected],
            "execution_note": "selected 是状态需要；execution_route 额外含引擎依赖前提",
            "fixed_route": False,
            "local_model_role": "auxiliary_only",
            "note": "本地模型只辅助；选层原则不由模型大小决定"}

