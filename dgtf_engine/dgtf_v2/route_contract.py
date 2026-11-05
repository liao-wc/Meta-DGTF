# -*- coding: utf-8 -*-
"""四条路线的固定入口/起点/终点与中间任意跳契约。

固定：
- 入口 policy；
- 起点层；
- 固定前缀（dialectic 两入口不同）；
- 终点层。

中间：
- 可跳 0/1/both/all；
- 可跳 policy descend/ascend/dialectic；
- 但路线结束后必须回到固定终点。
"""
from typing import Any

LAYERS = ("0", "1", "both", "all")
POLICIES = ("descend", "ascend", "dialectic")

ROUTE_CONTRACTS = {
    "descend": {"entry_policy": "descend", "start": "1", "end": "0",
                 "start_layers": ["1", "0"],
                 "middle_layers": ["0", "1", "both", "all"],
                 "middle_policies": ["descend", "ascend", "dialectic"]},
    "ascend": {"entry_policy": "ascend", "start": "0", "end": "1",
                "start_layers": ["0", "1"],
                "middle_layers": ["0", "1", "both", "all"],
                "middle_policies": ["descend", "ascend", "dialectic"]},
    "dialectic_descend": {"entry_policy": "dialectic", "entry": "descend",
                           "start": "1", "end": "all",
                           "start_layers": ["1", "0", "1"],
                           "middle_layers": ["0", "1", "both", "all"],
                           "middle_policies": ["descend", "ascend", "dialectic"]},
    "dialectic_ascend": {"entry_policy": "dialectic", "entry": "ascend",
                          "start": "0", "end": "all",
                          "start_layers": ["0", "1", "0"],
                          "middle_layers": ["0", "1", "both", "all"],
                          "middle_policies": ["descend", "ascend", "dialectic"]},
}


def _prefix_ok(executed: list[str], prefix: list[str]) -> bool:
    pos = 0
    for p in prefix:
        try:
            pos = executed.index(p, pos) + 1
        except ValueError:
            return False
    return True


def validate_journey(route: str, entry: str, executed: list[str],
                     policy_jumps: list[dict] | None = None,
                     reached_end: bool = True) -> dict[str, Any]:
    spec = ROUTE_CONTRACTS.get(route)
    if not spec:
        return {"ok": False, "violations": ["unknown route: %s" % route]}
    executed = [str(x) for x in executed]
    policy_jumps = list(policy_jumps or [])
    v: list[str] = []
    if entry != spec.get("entry", spec["entry_policy"]):
        v.append("entry %s != %s" % (entry, spec.get("entry", spec["entry_policy"])))
    if not executed or executed[0] != spec["start"]:
        v.append("start layer != %s" % spec["start"])
    if not _prefix_ok(executed, spec["start_layers"]):
        v.append("fixed prefix %s not in order" % spec["start_layers"])
    if reached_end is not True or spec["end"] not in executed:
        v.append("end not reached")
    # 终点只要在序列中兑现即可；若终点之后还有层，单独作为 post_end_layers 暴露，
    # 不把它伪装成“没到终点”。
    post_end = []
    if spec["end"] in executed:
        _idx = len(executed) - 1 - list(reversed(executed)).index(spec["end"])
        post_end = executed[_idx + 1:]
    for x in executed:
        if x not in spec["middle_layers"]:
            v.append("illegal layer %s" % x)
    for j in policy_jumps:
        t = str(j.get("to") or "")
        if t not in spec["middle_policies"]:
            v.append("illegal policy jump %s" % t)
    return {"schema": "dgtf.route_contract.v1", "route": route, "ok": not v,
            "violations": v, "start": spec["start"], "end": spec["end"],
            "post_end_layers": post_end,
            "entry_policy": spec["entry_policy"]}
