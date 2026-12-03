# -*- coding: utf-8 -*-
"""L1 符号与方法层：0 / 1 / ing / & / all，四路线，螺旋与停止。

全仓唯一的路由/层定义；其它模块从这里取，不再各写一份字符串。
"""
from __future__ import annotations

import re

LANES = (
    {"id": "0", "title": "修行", "symbol": "0",
     "contract": "挖尽未知、多轮试错；产物只能进候选池，不能成为最终答案"},
    {"id": "1", "title": "研究", "symbol": "1",
     "contract": "给出确定答案/执行；主答案来源；不得在结束前写 final"},
    {"id": "both", "title": "对撞", "symbol": "&",
     "contract": "两路并行、交叉验证；保留败方/悬置，不强行消解"},
    {"id": "all", "title": "元", "symbol": "all",
     "contract": "闭合决策/动作/未做/残余风险/出处；不改写前层产物"},
)
LANE_IDS = tuple(x["id"] for x in LANES)
LANE_BY_ID = {x["id"]: x for x in LANES}

ROUTE_PRESETS = {
    "chat": ("1", "all"),
    "tools": ("0", "1", "both", "all"),
    "research": ("0", "1", "both", "all"),
    "dry": ("1", "all"),
}

STOP_REASONS = (
    "ok", "relay", "all_failed", "no_backend", "timeout", "exception",
    "empty_answer", "blocked", "audit_blocked", "published_blocked",
    "legacy", "budget", "canceled",
)

_ROUTE_SPLIT = re.compile(r"[,/\s]+")


def normalize_route(route, default=("1", "all")) -> tuple:
    """接受 '0,1' / ['0','1'] / 'both'，按固定顺序返回合法子集。"""
    if route is None or route == "":
        return tuple(default)
    if isinstance(route, str):
        parts = [x for x in _ROUTE_SPLIT.split(route) if x]
    else:
        parts = [str(x) for x in (route or [])]
    wanted = set(parts)
    out = [x for x in LANE_IDS if x in wanted]
    return tuple(out or default)


def initial_state(route, max_rounds: int = 4) -> dict:
    return {"route": normalize_route(route), "rounds": 0,
            "max_rounds": max(1, int(max_rounds or 1)),
            "stop": "", "paused": False, "executed": [], "skipped": []}


def should_stop(state: dict, rounds: int = 0, errors: int = 0) -> str:
    """返回停止原因；空串表示继续。"""
    s = dict(state or {})
    if s.get("stop"):
        return str(s["stop"])
    if s.get("paused"):
        return "paused"
    if int(rounds or 0) > int(s.get("max_rounds") or 0):
        return "budget"
    if int(errors or 0) >= 3:
        return "exception"
    return ""


def lane_title(lane: str) -> str:
    return str((LANE_BY_ID.get(str(lane)) or {}).get("title") or lane)
