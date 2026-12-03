# -*- coding: utf-8 -*-
"""DGTF-style capability jump loop for Super Agent.

The control plane does not stop at the first engine choice. It observes the
result, records why it is insufficient, and jumps to the next capability
(agent_loop / dgtf_native / kernel_engine / backend_chain) until the goal is
met, the jump budget is exhausted, or no candidate remains.
"""
from __future__ import annotations

import copy

from dgtf_engine.sa.arch import symbolic

_REFUSAL = ("无法读取", "无法获取", "无法访问", "无法联网", "不能联网",
            "没有权限", "没有工具", "无法执行", "不能执行", "无法提供",
            "没有时钟", "无法读取时钟", "不能读取时钟", "我没有实时",
            "无法实时", "没有实时", "本层完成")
_TOOL_WORDS = ("今天", "日期", "现在", "几点", "当前", "实时", "最新", "天气",
               "新闻", "股价", "汇率", "搜索", "读取", "查看", "文件", "目录",
               "代码", "运行", "执行", "命令", "测试", "安装", "下载", "网页",
               "链接", "http", "readme", "git", "date", "time")


def _route(engine: str) -> list:
    if engine == "agent_loop":
        return list(symbolic.ROUTE_PRESETS["tools"])
    if engine in ("dgtf_native", "dgtf_engine", "kernel_engine"):
        return list(symbolic.ROUTE_PRESETS["research"])
    if engine == "dry":
        return list(symbolic.ROUTE_PRESETS["dry"])
    return list(symbolic.ROUTE_PRESETS["chat"])


def _candidates(initial: str, task: str) -> list:
    low = str(task or "").lower()
    tool_need = any(w in low for w in _TOOL_WORDS)
    if initial == "agent_loop":
        order = ["dgtf_native", "kernel_engine", "backend_chain"]
    elif initial in ("dgtf_native", "kernel_engine"):
        order = ["agent_loop", "kernel_engine" if initial == "dgtf_native"
                 else "dgtf_native", "backend_chain"]
    elif initial == "backend_chain":
        order = (["agent_loop", "dgtf_native", "kernel_engine"] if tool_need
                 else ["agent_loop", "dgtf_native"])
    else:
        order = ["agent_loop", "dgtf_native", "kernel_engine", "backend_chain"]
    out = []
    for e in order:
        if e != initial and e not in out:
            out.append(e)
    return out


def _refused(result: dict) -> bool:
    ans = str((result or {}).get("answer") or "")
    return any(w in ans for w in _REFUSAL)


def goal_met(result: dict) -> bool:
    return bool((result or {}).get("ok")) and bool(
        str((result or {}).get("answer") or "").strip()) and not _refused(result)


def _plan(base: dict, engine: str) -> dict:
    p = copy.deepcopy(base or {})
    p["engine"] = engine
    p["route"] = _route(engine)
    p["dispatch_plan"] = {}
    req = dict(p.get("request") or {})
    req["task"] = str(req.get("task") or "")
    p["request"] = req
    return p


def _ctx_for(engine: str, ctx: dict) -> dict:
    c = dict(ctx or {})
    if engine == "agent_loop":
        c["permission"] = "workspace-write"
        c["autonomy"] = "full"
        c["allow_web"] = True
        c["allowed_tools"] = list(c.get("allowed_tools") or ["*"])
    return c


def run_dynamic(exec_plan: dict, registry, ctx: dict = None, emit=None,
                runner=None, max_jumps: int = 3) -> dict:
    from dgtf_engine.sa.arch import engine as engine_mod
    c = dict(ctx or {})
    base = copy.deepcopy(exec_plan or {})
    initial = str(base.get("engine") or "backend_chain")
    task = str((base.get("request") or {}).get("task") or "")
    run = runner or engine_mod.run_engine
    tried = [initial]
    trace = []
    best = None
    result = run(_plan(base, initial), registry, _ctx_for(initial, c), emit=emit)
    trace.append({"jump": 0, "engine": initial,
                  "ok": bool((result or {}).get("ok")),
                  "stop": str((result or {}).get("stop_reason") or "")})
    if goal_met(result):
        result = dict(result or {})
        result["dynamic_jumps"] = trace
        return result
    best = result
    for i, engine in enumerate(_candidates(initial, task)[:max_jumps]):
        tried.append(engine)
        nxt = run(_plan(base, engine), registry, _ctx_for(engine, c), emit=emit)
        trace.append({"jump": i + 1, "engine": engine,
                      "ok": bool((nxt or {}).get("ok")),
                      "stop": str((nxt or {}).get("stop_reason") or "")})
        if nxt and (nxt.get("ok") or str(nxt.get("answer") or "").strip()):
            best = nxt
        if goal_met(nxt):
            best = dict(nxt or {})
            best["jumped_from"] = initial
            best["dynamic_jumps"] = trace
            return best
    out = dict(best or result or {})
    out["dynamic_jumps"] = trace
    return out
