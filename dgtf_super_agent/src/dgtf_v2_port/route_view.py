# -*- coding: utf-8 -*-
"""把 LayerScheduler 的实际路线渲染成可读审计行。只读 packed，不改判定。"""
from __future__ import annotations


def actual_route(packed: dict) -> dict:
    d = packed or {}
    ls = d.get("layer_scheduler") or {}
    goal = ls.get("goal") or {}
    trace = ls.get("trace") or []
    views = list((d.get("views") or {}).keys())
    executed = []
    for r in trace:
        if isinstance(r, dict) and r.get("action") == "executed":
            e = str(r.get("layer") or "")
            if e and e not in executed:
                executed.append(e)
    if not executed:
        executed = list(goal.get("traversed") or [])
    if not executed:
        executed = views
    added = [str(r.get("layer")) for r in trace
             if isinstance(r, dict) and r.get("action") == "add"]
    added_not_executed = [e for e in added if e not in executed]
    jumps = [{"from": r.get("from"), "to": r.get("to"), "why": r.get("why", "")}
             for r in trace if isinstance(r, dict) and r.get("action") == "jump_policy"]
    return {
        "schema": "dgtf.route_view.v1",
        "entry_policy": ls.get("entry_policy") or "",
        "current_policy": ls.get("current_policy") or ls.get("entry_policy") or "",
        "policy_path": list(ls.get("policy_path") or []),
        "start": goal.get("start"),
        "end": goal.get("end"),
        "reached_end": bool(goal.get("reached_end")),
        "traversed": list(goal.get("traversed") or []),
        "executed": executed,
        "views": views,
        "added": added,
        "added_not_executed": added_not_executed,
        "jumps": jumps,
        "enforce": bool(ls.get("enforce")),
        "shadow": bool(ls.get("shadow")),
    }


def render(packed: dict) -> str:
    r = actual_route(packed)
    if not r["entry_policy"]:
        return ""
    route = "→".join(r["traversed"]) or "—"
    extra = ""
    if r["jumps"]:
        extra += "；跳 policy " + "；".join(
            "%s→%s" % (j.get("from"), j.get("to")) for j in r["jumps"])
    if r["added_not_executed"]:
        extra += "；已申请未执行 " + ",".join(r["added_not_executed"])
    return ("**层调度（实际）**: 入口 %s %s→%s｜traversed %s｜reached_end=%s%s\n"
            % (r["entry_policy"], r["start"], r["end"], route,
               r["reached_end"], extra))
