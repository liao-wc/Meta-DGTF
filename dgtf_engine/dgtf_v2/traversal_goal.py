# -*- coding: utf-8 -*-
"""三条 traversal policy 的默认入口/终点契约（宪章级，不因工程改写）。

- descend：起点 1，终点 0；中间按状态机跳转；
- ascend：起点 0，终点 1；中间按状态机跳转；
- dialectic：起点 descend|ascend，终点 all；中间按状态机跳转。

中间过程包括 0/1/both/all 独立层与三条 policy 本身；0/1/both/all 各自独立保真。
"""
from __future__ import annotations

POLICIES = {
    "descend": {"start": "1", "end": "0", "start_desc": "从确定进入未知",
                "end_desc": "回到 0（未知/留白）", "entry_variants": []},
    "ascend": {"start": "0", "end": "1", "start_desc": "从空无构造确定",
               "end_desc": "到达 1（结构/可交付）", "entry_variants": []},
    "dialectic": {"start": "descend|ascend", "end": "all",
                  "start_desc": "从 descend 或 ascend 进入",
                  "end_desc": "到达 all（全息整合）",
                  "entry_variants": ["descend", "ascend"]},
}

LAYER_FIDELITY = {
    "0": "zero_contract",
    "1": "one_contract",
    "both": "both_argument",
    "all": "all_closure",
}

MIDDLE_LAYERS = ("0", "1", "both", "all")


def contract(policy: str) -> dict:
    p = POLICIES.get(str(policy))
    if not p:
        return {"ok": False, "error": "unknown_policy", "policy": str(policy)}
    return {"ok": True, "policy": str(policy), **p,
            "middle_layers": list(MIDDLE_LAYERS),
            "layer_fidelity": dict(LAYER_FIDELITY),
            "note": "中间过程可随状态机跳转；终点点必须兑现"}


def select_policy(question: str, state: dict | None = None) -> dict:
    """按状态/题面选 policy；只产建议，不自动改写入口。"""
    q = str(question or "")
    s = dict(state or {})
    if s.get("tension") or any(k in q for k in ("冲突", "矛盾", "张力", "对立", "二选一")):
        return {"policy": "dialectic", "why": "张力/冲突", "auto": False}
    if any(k in q for k in ("综合", "整合", "最终决策", "部署决策", "残余风险", "未解决")):
        return {"policy": "dialectic", "why": "整合/决策目标", "auto": False}
    if any(k in q for k in ("现有", "默认", "框架", "打破", "推翻", "重构")):
        return {"policy": "descend", "why": "已有框架需被打破", "auto": False}
    if any(k in q for k in ("从零", "新领域", "新兴", "未知", "什么是", "如何理解")):
        return {"policy": "ascend", "why": "新领域/构造", "auto": False}
    return {"policy": "ascend", "why": "默认保守", "auto": False}


def start_order(policy: str, route, dialectic_entry: str = "ascend") -> dict:
    """按 policy 起点重排 dispatch；终点由 should_stop 判断，不强行改后半。"""
    p = POLICIES.get(str(policy)) or {}
    r = [str(x) for x in (route or []) if str(x)]
    start = str(p.get("start") or "")
    picked = ""
    if str(policy) == "dialectic":
        picked = str(dialectic_entry or "ascend")
        if picked not in ("ascend", "descend"):
            picked = "ascend"
        start = "0" if picked == "ascend" else "1"
    if start in r:
        r = [start] + [x for x in r if x != start]
    return {"policy": str(policy), "start": start,
            "dialectic_entry": picked or None,
            "order": r, "changed": r != [str(x) for x in (route or [])]}


def goal_status(policy: str, traversed) -> dict:
    p = POLICIES.get(str(policy)) or {}
    seen = [str(x) for x in (traversed or [])]
    end = str(p.get("end") or "")
    return {"policy": str(policy), "start": p.get("start"), "end": end,
            "started": bool(seen), "reached_end": end in seen,
            "traversed": seen,
            "can_stop": bool(end and end in seen)}

