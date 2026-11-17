# -*- coding: utf-8 -*-
"""任意跳转原语：0/1/both/all 与三条 policy 的中间跳转，不假设顺序。

边界：
- 中间可任意跳、可回跳、可重复（由 max_jumps 限）；
- 入口 policy 的终点仍必须兑现（ascend→1，descend→0，dialectic→all）。
"""
from __future__ import annotations

ALLOWED_LAYERS = ("0", "1", "both", "all")
ALLOWED_POLICIES = ("descend", "ascend", "dialectic")
ENDPOINT = {"ascend": "1", "descend": "0", "dialectic": "all"}


def valid_layer(x: str) -> str:
    x = str(x or "").strip()
    if x not in ALLOWED_LAYERS:
        raise ValueError("非法层跳转目标: %r" % x)
    return x


def valid_policy(x: str) -> str:
    x = str(x or "").strip()
    if x not in ALLOWED_POLICIES:
        raise ValueError("非法 policy 跳转目标: %r" % x)
    return x


def parse_plan(text: str) -> list:
    out = []
    for part in str(text or "").replace(">", ",").split(","):
        p = part.strip()
        if p:
            out.append(valid_layer(p))
    return out


def parse_policy_plan(text: str) -> list:
    out = []
    for part in str(text or "").replace(">", ",").split(","):
        p = part.strip()
        if p:
            out.append(valid_policy(p))
    return out


def close_plan(plan, entry_policy: str) -> list:
    """终点必须兑现：若最后不是入口 policy 的终点，补一次终点。"""
    seq = list(plan or [])
    end = ENDPOINT.get(str(entry_policy or ""))
    if end and (not seq or seq[-1] != end):
        seq.append(end)
    return seq
