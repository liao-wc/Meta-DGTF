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


def _layer_map() -> dict:
    try:
        from ..dgtf_native.tool_ops import LAYER_BACKENDS, LAYER_TOOLS
        return {"tools": {k: list(v) for k, v in LAYER_TOOLS.items()},
                "backends": {k: list(v) for k, v in LAYER_BACKENDS.items()}}
    except Exception:
        return {}


def _native_run(task, c, executor, evidence, route, emit=None):
    from ..dgtf_native import run_native
    ctx = {
        "route": list(route),
        "native_evidence": list(evidence or []),
        "max_tokens": max(30000, int(c.get("max_tokens") or 0)),
        "max_calls": max(10, int(c.get("max_calls") or 0)),
        "max_wall_s": max(240.0, float(c.get("task_timeout_s") or 300)),
        "max_cost_cny": float(c.get("native_max_cost_cny") or 0.2),
        "run_id": str(c.get("run_id") or ""),
        "policy": "dialectic",
    }
    return run_native(str(task or ""), ctx=ctx, executor=executor,
                      root=str(c.get("root") or "."), emit=emit)


def _run_answer(task: str, llm, c: dict, emit=None) -> dict:
    """Fast native answer operation: no research/debate/closure layers."""
    import time as _t
    t0 = _t.time()
    sys_p = ("你是 Meta-DGTF 的 Super Agent。该任务被判定为纯回答，"
             "直接、简洁、准确地回答；不要输出研究结论、辩证综合、"
             "最终决策等 DGTF 层格式，不要描述执行过程。")
    sys_p += (chr(10) * 2) + now_line()
    msgs = [{"role": "system", "content": sys_p}]
    for h in (c.get("history") or [])[-12:]:
        if isinstance(h, dict):
            role = str(h.get("role") or "")
            content = str(h.get("content") or "").strip()
            if role in ("user", "assistant") and content:
                msgs.append({"role": role, "content": content[:4000]})
    msgs.append({"role": "user", "content": str(task or "")})
    events = []
    _ck = ""
    try:
        from .cache import AnswerCache, cache_source_fingerprint, default_cache
        if c.get("answer_cache", True) and not c.get("history"):
            _ck = AnswerCache.key("sa_core_fast", str(getattr(llm, "model", "")),
                                  str(task or ""), 800,
                                  cache_source_fingerprint(c.get("root") or "."))
            _hit = default_cache().get(_ck)
            if isinstance(_hit, dict) and _hit.get("answer"):
                _hit = dict(_hit)
                _hit["cached"] = True
                return _hit
    except Exception:
        _ck = ""
    try:
        msg = llm.chat(msgs, temperature=0.2, max_tokens=800)
        content = (msg.get("content") if isinstance(msg, dict)
                   else getattr(msg, "content", ""))
        answer = str(content or "").strip()
        err = ""
    except Exception as exc:  # noqa: BLE001
        answer = ""
        err = "%s: %s" % (type(exc).__name__, str(exc)[:160])
    ok = bool(answer)
    if emit:
        try:
            emit({"type": "answer_fast", "ok": ok})
        except Exception:
            pass
    _res = {
        "schema": contracts.ENGINE_SCHEMA, "name": "sa_core", "ok": ok,
        "answer": answer, "backend": "sa_core",
        "stop_reason": "ok" if ok else (err or "empty_answer"),
        "lanes": {"1": {"lane": "1", "title": "回答", "status":
                        "done" if ok else "error", "output": answer[:1200],
                        "tool_events": 0, "summary": ""}},
        "attempts": [{"backend": "sa_core", "ok": ok,
                      "note": "fast answer operation", "ms":
                      int((_t.time() - t0) * 1000)}],
        "evidence": [], "tools": 0, "changed": [], "tokens": 0,
        "plan": {}, "meta": {"engine": "sa_core",
                             "capability_class": "answer",
                             "native_control": "fast_answer",
                             "native_status": "done" if ok else "blocked"},
        "output": answer, "events": events,
        "ms": int((_t.time() - t0) * 1000), "fallback_from": "",
    }
    try:
        if _ck and ok:
            from .cache import default_cache
            default_cache().put(_ck, _res)
    except Exception:
        pass
    return _res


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
    if cap in ("answer", "chat"):
        return _run_answer(task, llm, c, emit=emit)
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
    _gate = None
    if c.get("native_gate", True):
        try:
            from ..dgtf_native.gate import gate as _gate_fn
            _gate = _gate_fn()
            if not _gate.acquire():
                return {
                    "schema": contracts.ENGINE_SCHEMA, "name": "sa_core",
                    "ok": False, "answer": "", "backend": "sa_core",
                    "stop_reason": "native_gate_timeout", "lanes": {},
                    "attempts": [{"backend": "sa_core", "ok": False,
                                  "note": "gate_timeout", "ms": 0}],
                    "evidence": [], "tools": 0, "changed": [], "tokens": 0,
                    "plan": {}, "meta": {"engine": "sa_core",
                                         "native_gate": _gate.snapshot()},
                    "output": "", "events": [],
                    "ms": int((time.time() - t0) * 1000), "fallback_from": "",
                }
        except Exception:
            _gate = None
    try:
        out = _native_run(task, c, executor, [], route, emit=emit)
    except Exception as exc:  # noqa: BLE001
        out = {"status": "blocked", "error": "%s: %s"
               % (type(exc).__name__, str(exc)[:160]), "results": {},
               "answer": "", "control_plane": "layer_scheduler"}
    finally:
        if _gate is not None:
            try:
                _gate.release()
                _gate.record_result(bool(out.get("answer")),
                                    float((time.time() - t0) * 1000))
            except Exception:
                pass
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
                 "layer_map": _layer_map(),
                 "capability_jumps": list(getattr(executor, "jumps", []) or []),
                 "native_gate": _gate.snapshot() if _gate is not None else {},
                 "native": {k: out.get(k) for k in
                            ("status", "control_plane", "route", "steps",
                             "jump_count", "budget", "error")}},
        "output": answer, "events": [],
        "ms": int((time.time() - t0) * 1000), "fallback_from": "",
    }
