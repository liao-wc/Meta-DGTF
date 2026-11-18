# -*- coding: utf-8 -*-
"""Super Agent core = DGTF native runtime, not an adapter.

One LayerScheduler / JumpStack / EML state machine owns the run.  The four
DGTF layers execute in-process.  Tools/evidence are an internal operation of
this runtime, not a second agent engine.
"""
from __future__ import annotations

import json
import time

from . import contracts, symbolic
from ..clock import now_line

_TOOL_WORDS = ("今天", "日期", "现在", "几点", "当前时间", "实时", "最新",
               "天气", "新闻", "股价", "汇率", "搜索", "读取", "查看", "文件",
               "目录", "代码", "运行", "执行", "命令", "测试", "安装", "下载",
               "网页", "链接", "http", "readme", "git", "date", "time")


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


def _msg_content(msg) -> str:
    if isinstance(msg, dict):
        return str(msg.get("content") or "")
    return str(getattr(msg, "content", "") or "")


def _msg_calls(msg) -> list:
    return list(getattr(msg, "tool_calls", None) or [])


def _tool_loop(task, llm, c, emit=None):
    """Tool operation inside the native run; not a second layer scheduler."""
    from ..autonomous import WorkspaceTools
    root = str(c.get("root") or ".")
    permission = str(c.get("permission") or "workspace-write")
    tools = WorkspaceTools(root, permission=permission,
                           search_fn=_search(bool(c.get("allow_web", True))),
                           external_tools=_external_tools())
    system = ("你是 Super Agent 的 DGTF 执行操作员。需要真实文件/命令/网络时"
              "调用工具；拿到证据后给出直接答案，不要描述过程。")
    system += (chr(10) * 2) + now_line()
    msgs = [{"role": "system", "content": system},
            {"role": "user", "content": str(task or "")}]
    evidence = []
    answer = ""
    for _i in range(max(2, int(c.get("max_tool_steps") or 6))):
        try:
            r = llm.chat(msgs, temperature=0.2, max_tokens=1200,
                         tools=tools.specs(), thinking="enabled",
                         reasoning_effort="high")
        except Exception:
            break
        calls = _msg_calls(r)
        content = _msg_content(r)
        if not calls:
            answer = content.strip()
            break
        if content:
            answer = content.strip()
        msgs.append({
            "role": "assistant", "content": content,
            "tool_calls": [{"id": str(getattr(x, "id", "")),
                            "type": "function",
                            "function": {"name": str(getattr(
                                getattr(x, "function", None), "name", "")),
                                "arguments": str(getattr(
                                    getattr(x, "function", None), "arguments",
                                    "{}") or "{}")}}
                           for x in calls]})
        for call in calls:
            fn = getattr(call, "function", None)
            name = str(getattr(fn, "name", "") or "")
            raw = str(getattr(fn, "arguments", "") or "{}")
            try:
                args = json.loads(raw) if raw.strip() else {}
            except Exception:
                args = {}
            if emit:
                try:
                    emit({"type": "tool_call", "tool": name, "args": args})
                except Exception:
                    pass
            try:
                res = tools.call(name, args)
            except Exception as exc:  # noqa: BLE001
                res = {"ok": False, "error": "%s: %s" % (type(exc).__name__,
                                                         str(exc)[:120])}
            try:
                out = json.dumps(res, ensure_ascii=False)[:6000]
            except Exception:
                out = str(res)[:6000]
            msgs.append({"role": "tool",
                         "tool_call_id": str(getattr(call, "id", "")),
                         "content": out})
            evidence.append({"title": "tool:" + name,
                             "url": "tool://" + name,
                             "claim": out[:1200], "date": ""})
    if not answer:
        for m in reversed(msgs):
            if m.get("role") == "assistant" and m.get("content"):
                answer = str(m["content"]).strip()
                break
    return answer, evidence


def _native_run(task, c, executor, evidence, route, emit=None):
    from ..dgtf_native import run_native
    ctx = {
        "route": list(route),
        "native_evidence": list(evidence or []),
        "max_tokens": int(c.get("max_tokens") or 30000),
        "max_calls": int(c.get("max_calls") or 10),
        "max_wall_s": float(c.get("task_timeout_s") or 300),
        "max_cost_cny": float(c.get("native_max_cost_cny") or 0.2),
        "run_id": str(c.get("run_id") or ""),
        "policy": "dialectic",
    }
    return run_native(str(task or ""), ctx=ctx, executor=executor,
                      root=str(c.get("root") or "."), emit=emit)


def run_core(exec_plan: dict, ctx: dict = None, emit=None) -> dict:
    from ..dgtf_native.executor import LLMLayerExecutor
    t0 = time.time()
    c = dict(ctx or {})
    req = dict(exec_plan.get("request") or {})
    task = str(req.get("task") or "")
    cap = str(exec_plan.get("capability_class")
              or ((exec_plan.get("decision") or {}).get("capability_class"))
              or "tools")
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
    tool_answer = ""
    evidence = []
    if cap in ("tools", "research"):
        try:
            tool_answer, evidence = _tool_loop(task, llm, c, emit=emit)
        except Exception:
            tool_answer, evidence = "", []
    route = (symbolic.ROUTE_PRESETS["tools"] if cap in ("tools", "research")
             else ("1", "all"))
    executor = LLMLayerExecutor(llm=llm)
    try:
        out = _native_run(task, c, executor, evidence, route, emit=emit)
    except Exception as exc:  # noqa: BLE001
        out = {"status": "blocked", "error": "%s: %s"
               % (type(exc).__name__, str(exc)[:160]), "results": {},
               "answer": "", "control_plane": "layer_scheduler"}
    answer = str(out.get("answer") or "").strip()
    status = str(out.get("status") or "blocked")
    lanes = {}
    for lid, rec in (out.get("results") or {}).items():
        lanes[str(lid)] = {"lane": str(lid), "title": str(lid),
                           "status": "done" if status == "done" else "error",
                           "output": str((rec or {}).get("summary") or ""),
                           "tool_events": 0, "summary": ""}
    if not answer and tool_answer:
        answer = tool_answer
        status = "done"
    ok = bool(answer) and status == "done"
    tools_n = sum(1 for e in evidence if str(e.get("title") or "").startswith("tool:"))
    return {
        "schema": contracts.ENGINE_SCHEMA, "name": "sa_core", "ok": ok,
        "answer": answer, "backend": "sa_core",
        "stop_reason": "ok" if ok else (out.get("error") or status),
        "lanes": lanes,
        "attempts": [{"backend": "sa_core", "ok": ok,
                      "note": "native %s cap=%s tools=%d"
                              % (out.get("control_plane") or "", cap, tools_n),
                      "ms": int((time.time() - t0) * 1000)}],
        "evidence": list(evidence or []) + list(out.get("results") or {}),
        "tools": tools_n,
        "changed": [], "tokens": 0, "plan": {},
        "meta": {"engine": "sa_core", "capability_class": cap,
                 "native_control": out.get("control_plane") or "",
                 "native_status": status,
                 "native": {k: out.get(k) for k in
                            ("status", "control_plane", "route", "steps",
                             "jump_count", "budget", "error")}},
        "output": answer, "events": [],
        "ms": int((time.time() - t0) * 1000), "fallback_from": "",
    }
