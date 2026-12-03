# -*- coding: utf-8 -*-
"""DGTF 三种 traversal policy 的 shadow 规划器（不改推理行为）。

三条公式 → 三种“计划”：
  descend   : 1 → 0 → both → all（从确定出发，主动进入未知）
  ascend    : 0 → 1 → both → all（从空无出发，逐步构造）
  dialectic : 0 → 1 → both → 0 → 1 → all（交替生成，整体重构）

当前只记录计划，不改变引擎实际层序；executed 永远 false。
"""
from __future__ import annotations

POLICIES = ("descend", "ascend", "dialectic")

PLANS = {
    "descend": ["1", "0", "both", "all"],
    "ascend": ["0", "1", "both", "all"],
    "dialectic": ["0", "1", "both", "0", "1", "all"],
}

DESCEND_KW = ("是否应该", "应继续", "现有框架", "已有框架", "默认", "优先",
              "还要不要", "继续用", "是否保留", "是否应")
ASCEND_KW = ("什么是", "如何理解", "为什么", "新领域", "新概念", "未知",
             "定义", "怎么开始", "从零", "空白")
DIALECTIC_KW = ("跨学科", "矛盾", "张力", "冲突", "对立", "深层", "本质",
                "宇宙", "文明", "创造", "命运", "两者", "同时")


def select_policy(question: str, route=None) -> dict:
    q = str(question or "")
    route = [str(x) for x in (route or [])]
    if any(k in q for k in DIALECTIC_KW):
        policy, why = "dialectic", "题面含跨域/矛盾/深层语义"
    elif any(k in q for k in ASCEND_KW):
        policy, why = "ascend", "题面是从空无/新概念出发"
    elif any(k in q for k in DESCEND_KW):
        policy, why = "descend", "题面已有框架/默认/去留判断"
    else:
        policy, why = "dialectic", "未命中规则，按交替生成保守规划"
    return {"policy": policy, "reason": why, "order": list(PLANS[policy]),
            "shadow": True, "executed": False,
            "note": "只记录计划；未改变引擎层序，不冒充三种路径已执行"}

