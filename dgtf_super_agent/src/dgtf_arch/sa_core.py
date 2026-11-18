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

def _llm(ctx):
    try:
        from ..dgtf_native.executor import _llm_from_ctx
        return _llm_from_ctx(ctx)
    except Exception:
        return None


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
    route = (symbolic.ROUTE_PRESETS["tools"] if cap in ("tools", "research")
             else ("1", "all"))
    base = LLMLayerExecutor(llm=llm)
    executor = base
    if cap in ("tools", "research"):
        from ..dgtf_native.tool_ops import NativeToolExecutor
        executor = NativeToolExecutor(
            base, llm, str(c.get("root") or "."),
            str(c.get("permission") or "workspace-write"),
            bool(c.get("allow_web", True)),
            int(c.get("max_tool_steps") or 6), emit=emit)
    try:
        out = _native_run(task, c, executor, [], route, emit=emit)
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
    ok = bool(answer) and status == "done"
    _tool_ev = list(getattr(executor, "evidence", None) or [])
    tools_n = len(_tool_ev)
    return {
        "schema": contracts.ENGINE_SCHEMA, "name": "sa_core", "ok": ok,
        "answer": answer, "backend": "sa_core",
        "stop_reason": "ok" if ok else (out.get("error") or status),
        "lanes": lanes,
        "attempts": [{"backend": "sa_core", "ok": ok,
                      "note": "native %s cap=%s tools=%d"
                              % (out.get("control_plane") or "", cap, tools_n),
                      "ms": int((time.time() - t0) * 1000)}],
        "evidence": _tool_ev,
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
