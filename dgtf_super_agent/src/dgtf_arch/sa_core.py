# -*- coding: utf-8 -*-
"""Super Agent core engine.

This is not another adapter in the engine registry: it is the in-process
four-layer execution loop (observe / research / debate / integrate) with
real tools, web and workspace, owned directly by Super Agent.  The outer
11-layer control plane audits and publishes its output.
"""
from __future__ import annotations

import copy
import time

from . import contracts, philosophy, symbolic
from ..clock import now_line


def _llm(ctx):
    try:
        from ..dgtf_native.executor import _llm_from_ctx
        return _llm_from_ctx(ctx)
    except Exception:
        return None


def _search(allow_web):
    if not allow_web:
        return None
    try:
        from .. import web_search as _ws
        return lambda q, n=5: _ws.search(q, max_results=n)
    except Exception:
        return None


def _external_tools():
    try:
        from ..executor_port import _official_tools
        return _official_tools()
    except Exception:
        return None


def _run_answer(task: str, llm, c: dict, emit=None) -> dict:
    import time as _t
    t0 = _t.time()
    events = []
    def _emit(ev):
        events.append(ev)
        if emit is not None:
            try:
                emit(ev)
            except Exception:
                pass
    sys_p = ("你是 Meta-DGTF 的 Super Agent 内核。当前任务被调度器判定为"
             "纯回答（不需要工具），直接、准确、简洁地回答问题。")
    sys_p += (chr(10) * 2) + now_line()
    msgs = [{"role": "system", "content": sys_p}]
    for h in (c.get("history") or [])[-12:]:
        if isinstance(h, dict):
            role = str(h.get("role") or "")
            content = str(h.get("content") or "").strip()
            if role in ("user", "assistant") and content:
                msgs.append({"role": role, "content": content[:4000]})
    msgs.append({"role": "user", "content": str(task or "")})
    try:
        msg = llm.chat(msgs, temperature=0.3, max_tokens=1200)
        answer = str((msg or {}).get("content") if isinstance(msg, dict)
                     else getattr(msg, "content", "") or "").strip()
    except Exception as exc:  # noqa: BLE001
        answer = ""
        err = "%s: %s" % (type(exc).__name__, str(exc)[:160])
    else:
        err = ""
    ok = bool(answer)
    return {
        "schema": contracts.ENGINE_SCHEMA, "name": "sa_core", "ok": ok,
        "answer": answer, "backend": "sa_core",
        "stop_reason": "ok" if ok else (err or "empty_answer"),
        "lanes": {"1": {"lane": "1", "title": "研究", "status":
                        "done" if ok else "error", "output": answer[:1200],
                        "tool_events": 0, "summary": ""}},
        "attempts": [{"backend": "sa_core", "ok": ok,
                      "note": "answer class: no tools", "ms":
                      int((_t.time() - t0) * 1000)}],
        "evidence": [], "tools": 0, "changed": [], "tokens": 0,
        "plan": {}, "meta": {"engine": "sa_core",
                             "capability_class": "answer"},
        "output": answer, "events": events[-80:],
        "ms": int((_t.time() - t0) * 1000), "fallback_from": "",
    }


def run_core(exec_plan: dict, ctx: dict = None, emit=None) -> dict:
    from ..autonomous import run_autonomous
    t0 = time.time()
    c = dict(ctx or {})
    req = dict(exec_plan.get("request") or {})
    task = str(req.get("task") or "")
    root = str(c.get("root") or req.get("root") or ".")
    budget = dict(exec_plan.get("budget") or {})
    permission = str(c.get("permission") or "workspace-write")
    allow_web = bool(c.get("allow_web", True))
    max_steps = max(4, int(c.get("max_steps") or 8))
    max_tools = max(4, int(c.get("max_tool_steps") or 8))
    max_wall = max(60.0, float(c.get("task_timeout_s")
                               or budget.get("max_wall_s") or 300))
    llm = _llm(c)
    if llm is None:
        return {
            "schema": contracts.ENGINE_SCHEMA, "name": "sa_core", "ok": False,
            "answer": "", "backend": "sa_core",
            "stop_reason": "no_llm_credential", "lanes": {},
            "attempts": [{"backend": "sa_core", "ok": False,
                          "note": "no_llm_credential", "ms": 0}],
            "evidence": [], "tools": 0, "changed": [], "tokens": 0,
            "plan": {}, "meta": {"engine": "sa_core"}, "output": "",
            "events": [], "ms": int((time.time() - t0) * 1000),
            "fallback_from": "",
        }
    _cap = str(exec_plan.get("capability_class")
               or ((exec_plan.get("decision") or {}).get("capability_class"))
               or "tools")
    _answer_attempt = None
    if _cap in ("answer", "chat"):
        _answer_attempt = _run_answer(task, llm, c, emit=emit)
        _ans = str(_answer_attempt.get("answer") or "")
        _refused = any(w in _ans for w in (
            "无法读取", "无法获取", "无法访问", "无法联网", "没有权限",
            "没有工具", "无法执行", "不能执行", "无法提供", "没有时钟",
            "不能读取时钟", "无法读取时钟", "我没有实时", "无法实时"))
        if _answer_attempt.get("ok") and _ans.strip() and not _refused:
            return _answer_attempt
        # 一次回答解决不了：不结束，转入运行时工具循环。
    instructions = philosophy.system_rules() + (chr(10) * 2) + now_line()
    events = []
    def _emit(ev):
        events.append(ev)
        if emit is not None:
            try:
                emit(ev)
            except Exception:
                pass
    try:
        res = run_autonomous(
            task, llm, root, _emit, permission=permission,
            max_steps=max_steps, max_tool_steps=max_tools,
            max_wall_seconds=max_wall, memory=str(c.get("_workspace_context") or ""),
            search_fn=_search(allow_web), self_review=False,
            external_tools=_external_tools(),
            model=str(__import__("os").getenv("DGTF_CORE_MODEL") or
                      __import__("os").getenv("DGTF_NATIVE_MODEL") or
                      "deepseek-flash"),
            instructions=instructions,
            route=list(exec_plan.get("route") or symbolic.ROUTE_PRESETS["tools"]),
            target_route=list(exec_plan.get("route") or symbolic.ROUTE_PRESETS["tools"]),
        )
    except Exception as exc:  # noqa: BLE001
        return {
            "schema": contracts.ENGINE_SCHEMA, "name": "sa_core", "ok": False,
            "answer": "", "backend": "sa_core",
            "stop_reason": "exception: %s" % str(exc)[:200], "lanes": {},
            "attempts": [{"backend": "sa_core", "ok": False,
                          "note": "%s: %s" % (type(exc).__name__, str(exc)[:160]),
                          "ms": int((time.time() - t0) * 1000)}],
            "evidence": [], "tools": 0, "changed": [], "tokens": 0,
            "plan": {}, "meta": {"engine": "sa_core"}, "output": "",
            "events": events[-200:], "ms": int((time.time() - t0) * 1000),
            "fallback_from": "",
        }
    total = dict((res or {}).get("total") or {})
    syn = dict((res or {}).get("synthesis") or {})
    answer = str(total.get("answer") or syn.get("answer") or "").strip()
    status = str(total.get("status") or "done")
    lanes = {}
    for s in (total.get("steps") or []):
        sid = str((s or {}).get("step_id") or "")
        if sid in symbolic.LANE_IDS:
            lanes[sid] = {"lane": sid, "title": sid,
                          "status": "done" if s.get("ok", True) else "error",
                          "output": str(s.get("summary") or ""),
                          "tool_events": 0, "summary": ""}
    ok = bool(answer) and status == "done"
    if not ok and _answer_attempt is not None:
        _answer_attempt["stop_reason"] = "answer_incomplete_tools_failed"
        _answer_attempt["meta"]["adjusted_from"] = "answer"
        return _answer_attempt
    tools = sum(1 for e in events if isinstance(e, dict)
                and e.get("type") == "tool_call")
    return {
        "schema": contracts.ENGINE_SCHEMA, "name": "sa_core", "ok": ok,
        "answer": answer, "backend": "sa_core",
        "stop_reason": "ok" if ok else status, "lanes": lanes,
        "attempts": [{"backend": "sa_core", "ok": ok,
                      "note": "four-layer core status=%s tools=%d"
                              % (status, tools),
                      "ms": int((time.time() - t0) * 1000)}],
        "evidence": list(total.get("evidence") or []),
        "tools": tools, "changed": [], "tokens": 0, "plan": {},
        "meta": {"engine": "sa_core", "status": status,
                 "cache_hits": int(total.get("cache_hits") or 0)},
        "output": answer, "events": events[-200:],
        "ms": int((time.time() - t0) * 1000), "fallback_from": "",
    }
