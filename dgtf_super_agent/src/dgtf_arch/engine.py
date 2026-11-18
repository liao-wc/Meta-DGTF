# -*- coding: utf-8 -*-
"""L5 引擎层：四层执行 + 停止契约 + 适配器。

适配器：
- backend_chain：现有 backend_dispatch 调度链（只产生 lane 1 + 确定性 all）
- agent_loop：现有 run_autonomous 四层工具循环（产生真实 0/1/both/all）
- dgtf_engine：DGTF 生产引擎（产物链接；无法读到的 lane 诚实标 skipped）
- dry：演练

EnginePort 只负责“跑一次”，不做审计/发布；输出统一成 EngineResult dict。
"""
from __future__ import annotations

import copy
import time
from pathlib import Path

from . import contracts, philosophy, symbolic
from .cache import (AnswerCache, cache_source_fingerprint,
                    default_cache)


def _json_fp(d: dict) -> str:
    import json
    return json.dumps(d, ensure_ascii=False, sort_keys=True)


def _now_ms(t0: float) -> int:
    return int((time.time() - float(t0 or time.time())) * 1000)


def engine_result(name: str, ok: bool = False, answer: str = "",
                  backend: str = "", stop_reason: str = "",
                  lanes=None, attempts=None, evidence=None, tools: int = 0,
                  changed=None, tokens: int = 0, plan=None, meta=None,
                  output: str = "", events=None, ms: int = 0,
                  fallback_from: str = "") -> dict:
    return {
        "schema": contracts.ENGINE_SCHEMA,
        "name": str(name or ""),
        "ok": bool(ok),
        "answer": str(answer or ""),
        "backend": str(backend or ""),
        "stop_reason": str(stop_reason or ("ok" if ok else "")),
        "lanes": dict(lanes or {}),
        "attempts": list(attempts or []),
        "evidence": list(evidence or [])[:40],
        "tools": int(tools or 0),
        "changed": list(changed or [])[:100],
        "tokens": int(tokens or 0),
        "plan": dict(plan or {}),
        "meta": dict(meta or {}),
        "output": str(output or "")[:4000],
        "events": list(events or [])[-200:],
        "ms": int(ms or 0),
        "fallback_from": str(fallback_from or ""),
    }


def _lane(lane: str, status: str = "done", output: str = "",
          tools: int = 0, summary: str = "", **extra) -> dict:
    row = {"lane": str(lane), "title": symbolic.lane_title(lane),
           "status": str(status), "output": str(output or "")[:4000],
           "tool_events": int(tools or 0), "summary": str(summary or "")[:1200]}
    row.update(extra or {})
    return row


class BackendChainEngine:
    """现有后端调度链；保留原有降级/留痕，只包一层 EngineResult。"""
    name = "backend_chain"

    def __init__(self, registry):
        self.registry = registry

    def run(self, exec_plan: dict, ctx: dict, emit=None) -> dict:
        from .. import backend_dispatch as bd
        t0 = time.time()
        req = dict(exec_plan.get("request") or {})
        task = str(req.get("task") or "")
        planned = dict(exec_plan.get("dispatch_plan") or {})
        out = bd.dispatch(task, ctx, self.registry, emit=emit, planned=planned)
        answer = str(out.get("answer") or "")
        lanes = {}
        if answer:
            lanes["1"] = _lane("1", "done" if out.get("ok") else "error",
                               answer)
        if answer:
            lanes["all"] = _lane("all", "done",
                                 "闭合：answer_present=%s；证据=%d"
                                 % (bool(answer), len(out.get("attempts") or [])))
        return engine_result(
            self.name, ok=bool(out.get("ok")), answer=answer,
            backend=str(out.get("backend") or ""),
            stop_reason=str(out.get("stop_reason") or ""),
            lanes=lanes, attempts=list(out.get("attempts") or []),
            plan=dict(out.get("plan") or {}), meta=dict(out.get("meta") or {}),
            output=str(out.get("output") or ""), ms=_now_ms(t0))


def _history_memory(history) -> str:
    rows = []
    for h in list(history or [])[-12:]:
        if not isinstance(h, dict):
            continue
        role = str(h.get("role") or "")
        text = str(h.get("content") or "").strip()
        if not text:
            continue
        rows.append(("用户：" if role == "user" else "助手：") + text[:1200])
    return "\n".join(rows)[:5000]


class AgentLoopEngine:
    """四层工具循环；复用 RemoteExecutor 的密钥/搜索/官方工具接线。"""
    name = "agent_loop"

    def __init__(self, registry):
        self.registry = registry

    def run(self, exec_plan: dict, ctx: dict, emit=None) -> dict:
        from ..executor_port import RemoteExecutor
        t0 = time.time()
        req = dict(exec_plan.get("request") or {})
        task = str(req.get("task") or "")
        budget = dict(exec_plan.get("budget") or {})
        c = dict(ctx or {})
        state = {
            "goal": task,
            "root": str(c.get("root") or req.get("root") or "."),
            "permission": str(c.get("permission") or req.get("permission")
                              or "workspace-write"),
            "allow_web": bool(c.get("allow_web", True)),
            "memory": _history_memory(req.get("history")),
            "instructions": philosophy.system_rules() + (chr(10) * 2) + __import__("dgtf_super_agent.src.clock", fromlist=["now_line"]).now_line(),
            "route": list(exec_plan.get("route") or ()),
            "target_route": list(exec_plan.get("route") or ()),
        }
        # 旧链经验：层内检索/工作区证据只读注入，不改变纯对话答案。
        _ret = dict(c.get("_retrieval") or {})
        _mem = str(state.get("memory") or "")
        if _ret.get("items"):
            _lines = []
            for _it in (_ret.get("items") or [])[:5]:
                _lines.append("- " + str((_it or {}).get("claim")
                                         or (_it or {}).get("title")
                                         or (_it or {}).get("url") or "")[:500])
            _mem += "\n【检索证据】\n" + "\n".join(_lines)
        _wctx = str(c.get("_workspace_context") or "")
        if _wctx:
            _mem += "\n【工作区证据】\n" + _wctx[:6000]
        state["memory"] = _mem[-12000:]
        ex = RemoteExecutor(max_steps=int(budget.get("max_steps") or 4),
                            max_tool_steps=int(budget.get("max_tool_steps") or 4))
        evs = []

        def _on_ev(ev):
            evs.append(ev)
            if emit is not None:
                try:
                    emit(ev)
                except Exception:
                    pass

        try:
            st = ex.run(state, timeout_s=float(budget.get("max_wall_s") or 240),
                        emit=_on_ev)
        except Exception as exc:  # noqa: BLE001
            return engine_result(self.name, ok=False,
                                 stop_reason="exception",
                                 attempts=[{"backend": "remote", "ok": False,
                                            "note": "%s: %s" % (type(exc).__name__,
                                                                str(exc)[:160]),
                                            "ms": _now_ms(t0)}],
                                 events=evs, ms=_now_ms(t0))
        raw = dict(getattr(st, "raw", None) or {})
        total = dict(raw.get("total") or {})
        syn = dict(raw.get("synthesis") or {})
        lanes = {}
        route = set(exec_plan.get("route") or ())
        executed = set(str(x) for x in (syn.get("executed") or []))
        for s in (total.get("steps") or []):
            lid = str((s or {}).get("step_id") or "")
            if lid not in symbolic.LANE_IDS:
                continue
            if route and lid not in route and lid not in executed:
                continue
            lanes[lid] = _lane(
                lid, "done" if (s or {}).get("ok", True) else "error",
                str((s or {}).get("summary") or ""),
                summary=str((s or {}).get("title") or ""))
        answer = str(total.get("answer") or syn.get("answer")
                     or getattr(st, "output", "") or "")
        if not answer:
            # 工具循环 done 但没给最终答案时，用最后一条有内容的层输出兜底，
            # 避免 full 模式出现「工具都成功了但审计无答案」的假失败。
            for _lid in ("all", "both", "1", "0"):
                _lane_out = str((lanes.get(_lid) or {}).get("output") or "").strip()
                if _lane_out:
                    answer = _lane_out
                    break
        done_ev = next((e for e in reversed(evs)
                        if isinstance(e, dict) and e.get("type") == "done"), {})
        status = str(total.get("status") or getattr(st, "note", "") or "")
        stop = str(done_ev.get("stop_reason") or total.get("stop_reason")
                   or (status if status != "done" else "ok"))
        evidence = list(total.get("evidence") or [])
        tools = sum(1 for e in evs if isinstance(e, dict)
                    and e.get("type") == "tool_call")
        meta_out = {"executed": sorted(executed),
                    "warning": done_ev.get("warning") or ""}
        try:
            from . import kernel as _kernel
            meta_out["kernel_pack"] = _kernel.pack(
                task, answer, evidence, {"executed": sorted(executed)})
        except Exception as exc:  # noqa: BLE001
            meta_out["kernel_error"] = "%s: %s" % (type(exc).__name__,
                                                   str(exc)[:160])
        return engine_result(
            self.name, ok=bool(getattr(st, "ok", False)), answer=answer,
            backend=str((exec_plan.get("dispatch_plan") or {}).get("chosen")
                        or "remote"),
            stop_reason=stop, lanes=lanes,
            attempts=[{"backend": "agent_loop", "ok": bool(getattr(st, "ok", False)),
                       "note": "四层循环：" + (status or "?"),
                       "ms": _now_ms(t0)}],
            evidence=evidence, tools=tools,
            changed=list(done_ev.get("changed") or []),
            tokens=int(done_ev.get("tokens") or 0),
            plan=dict(exec_plan.get("dispatch_plan") or {}),
            meta=meta_out,
            output=str(getattr(st, "output", "") or ""),
            events=evs, ms=_now_ms(t0))


class DGTFEngine:
    """DGTF 生产引擎适配器：只通过注册表里的 engine 端口调用，不直接 import 引擎。"""
    name = "dgtf_engine"

    def __init__(self, registry):
        self.registry = registry

    def run(self, exec_plan: dict, ctx: dict, emit=None) -> dict:
        t0 = time.time()
        req = dict(exec_plan.get("request") or {})
        task = str(req.get("task") or "")
        backend = self.registry.get("engine") if self.registry is not None else None
        if backend is None:
            return engine_result(self.name, ok=False,
                                 stop_reason="no_backend",
                                 attempts=[{"backend": "engine", "ok": False,
                                            "note": "engine 后端未注册",
                                            "ms": _now_ms(t0)}],
                                 ms=_now_ms(t0))
        try:
            ok, why = backend.available(dict(ctx or {}))
        except Exception as exc:  # noqa: BLE001
            ok, why = False, "%s: %s" % (type(exc).__name__, str(exc)[:120])
        if not ok:
            return engine_result(self.name, ok=False,
                                 stop_reason="no_backend",
                                 attempts=[{"backend": "engine", "ok": False,
                                            "note": str(why or "不可用")[:160],
                                            "ms": _now_ms(t0)}],
                                 ms=_now_ms(t0))
        try:
            r = backend.run(task, dict(ctx or {}), emit=emit)
        except Exception as exc:  # noqa: BLE001
            return engine_result(self.name, ok=False, stop_reason="exception",
                                 attempts=[{"backend": "engine", "ok": False,
                                            "note": "%s: %s" % (type(exc).__name__,
                                                                str(exc)[:160]),
                                            "ms": _now_ms(t0)}],
                                 ms=_now_ms(t0))
        answer = str(getattr(r, "answer", "") or "")
        meta = dict(getattr(r, "meta", None) or {})
        try:
            from . import kernel as _kernel
            meta["kernel_pack"] = _kernel.pack(
                task, answer, [], {"executed": ["1", "all"]})
            meta["kernel_engine"] = _kernel.engine_path()
        except Exception as exc:  # noqa: BLE001
            meta["kernel_error"] = "%s: %s" % (type(exc).__name__,
                                               str(exc)[:160])
        lanes = {}
        if answer:
            lanes["1"] = _lane("1", "done", answer)
            lanes["all"] = _lane("all", "done", "闭合：引擎产物 "
                                 + str(meta.get("engine_output") or meta.get("engine_task_id") or ""))
        return engine_result(
            self.name, ok=bool(getattr(r, "ok", False)), answer=answer,
            backend="engine", stop_reason="ok" if getattr(r, "ok", False) else "all_failed",
            lanes=lanes,
            attempts=[{"backend": "engine", "ok": bool(getattr(r, "ok", False)),
                       "note": str(getattr(r, "note", "") or "")[:160],
                       "ms": _now_ms(t0)}],
            plan=dict(exec_plan.get("dispatch_plan") or {}),
            meta=meta, output=str(getattr(r, "output", "") or ""),
            ms=_now_ms(t0))


class KernelEngine:
    """SA 内置移植内核：调用 dgtf_v2_port/engine/Meta-DGTF-V2.4.1.py。"""
    name = "kernel_engine"

    def __init__(self, registry):
        self.registry = registry

    def run(self, exec_plan: dict, ctx: dict, emit=None) -> dict:
        from . import kernel as _kernel
        t0 = time.time()
        req = dict(exec_plan.get("request") or {})
        task = str(req.get("task") or "")
        budget = dict(exec_plan.get("budget") or {})
        c = dict(ctx or {})
        c["root"] = str(c.get("root") or req.get("root")
                        or contracts.default_root())
        c["route"] = list(exec_plan.get("route") or ())
        c["rounds"] = int(c.get("rounds") or 1)
        r = _kernel.run_engine(
            task, c, emit=emit,
            timeout_s=float(budget.get("max_wall_s") or 300))
        answer = str(r.get("answer") or "")
        lanes = dict(r.get("lanes") or {})
        if answer and "1" not in lanes:
            lanes["1"] = _lane("1", "done", answer)
        if answer and "all" not in lanes:
            lanes["all"] = _lane("all", "done", "闭合：kernel_engine 产物")
        err = str(r.get("error") or "")
        stop = "ok" if r.get("ok") else (
            "timeout" if err == "timeout" else "all_failed")
        meta = {"kernel_pack_path": str(r.get("pack_path") or ""),
                "kernel_engine_file": str(r.get("engine") or ""),
                "kernel_rc": int(r.get("rc") or 0),
                "kernel_stdout_tail": str(r.get("stdout_tail") or "")[-2000:],
                "kernel_stderr_tail": str(r.get("stderr_tail") or "")[-1000:]}
        try:
            meta["kernel_pack"] = _kernel.pack(
                task, answer, [], {"executed": sorted(lanes)})
        except Exception as exc:  # noqa: BLE001
            meta["kernel_error"] = "%s: %s" % (type(exc).__name__,
                                               str(exc)[:160])
        return engine_result(
            self.name, ok=bool(r.get("ok")), answer=answer,
            backend="kernel_engine", stop_reason=stop, lanes=lanes,
            attempts=[{"backend": "kernel_engine", "ok": bool(r.get("ok")),
                       "note": ("rc=%s" % r.get("rc")) if r.get("ok")
                       else (err or "kernel engine failed")[:160],
                       "ms": int(r.get("ms") or _now_ms(t0))}],
            plan=dict(exec_plan.get("dispatch_plan") or {}),
            meta=meta, output=answer,
            events=[], ms=int(r.get("ms") or _now_ms(t0)))




class DGTFNativeEngine:
    """原生三平面：LayerScheduler/JumpStack/EML/四层契约（1:1 参考执行面）。

    当前执行面使用 ReferenceExecutor（确定性），用于架构验证；
    真实 LLM 层执行器的接入不改变控制面/契约闸。
    """
    name = "dgtf_native"

    def __init__(self, registry):
        self.registry = registry

    def run(self, exec_plan: dict, ctx: dict, emit=None) -> dict:
        from ..dgtf_native import run_native
        from ..dgtf_native.executor import LLMLayerExecutor
        t0 = time.time()
        req = dict(exec_plan.get("request") or {})
        task = str(req.get("task") or "")
        c = dict(ctx or {})
        executor = c.get("native_executor") or LLMLayerExecutor()
        _root_native = Path(c.get("root") or contracts.default_root())
        _cache = default_cache()
        _cache_key = AnswerCache.key(
            "dgtf_native", str(__import__("os").getenv("DGTF_NATIVE_MODEL", "")),
            task, 0, _json_fp({
                "route": list(c.get("route") or []),
                "control": c.get("native_control") or "",
                "policy": c.get("native_policy") or "",
                "retrieval": str(c.get("native_retrieval")),
                "root": str(_root_native),
                "files": cache_source_fingerprint(_root_native, 800),
            }))
        _cached = None
        _cache_safe = (c.get("native_cache", True)
                       and not c.get("allow_web")
                       and not c.get("native_retrieval"))
        if _cache_safe and task:
            _cached = _cache.get(_cache_key)
        if _cached:
            out = copy.deepcopy(_cached)
            out["cached"] = True
        else:
            out = None
        _evidence = list(c.get("native_evidence") or [])
        _native_retrieval = c.get("native_retrieval")
        if _native_retrieval is None:
            _auto = str(__import__("os").getenv(
                "DGTF_SA_NATIVE_RETRIEVAL", "auto") or "auto").lower()
            _native_retrieval = bool(
                _auto in ("auto", "1", "on", "true")
                and c.get("allow_web")
                and not c.get("no_web"))
        if out is None and _native_retrieval and not _evidence:
            try:
                from ..dgtf_native.evidence import retrieve
                _ev = retrieve(task, max_results=int(c.get("native_retrieval_n") or 3))
                _evidence = list(_ev.get("rows") or [])
            except Exception:
                _evidence = []
        if out is None and c.get("native_tools") and not _evidence:
            try:
                from ..dgtf_native.tool_broker import collect as _tool_collect
                _evidence = _tool_collect(task, _root_native,
                                          max_items=int(c.get("native_tools_n") or 3))
            except Exception:
                _evidence = []
        if out is None:
            # App 的全局预算常小于 native 五层所需 token；native 使用独立
            # 最小预算，避免跑到一半 budget_insufficient 后回退 backend_chain。
            _native_ctx = dict(c)
            try:
                _min_tokens = int(__import__("os").getenv(
                    "DGTF_NATIVE_MIN_TOKENS", "30000") or 30000)
                _min_calls = int(__import__("os").getenv(
                    "DGTF_NATIVE_MIN_CALLS", "10") or 10)
                _native_ctx["max_tokens"] = max(
                    _min_tokens, int(_native_ctx.get("native_max_tokens")
                                     or _native_ctx.get("max_tokens") or 0))
                _native_ctx["max_calls"] = max(
                    _min_calls, int(_native_ctx.get("native_max_calls")
                                    or _native_ctx.get("max_calls") or 0))
            except Exception:
                pass
            try:
                out = run_native(task, ctx=dict(_native_ctx,
                                                run_id=str(c.get("run_id") or ""),
                                                native_evidence=_evidence),
                                 executor=executor, root=_root_native,
                                 emit=emit)
            except Exception as exc:  # noqa: BLE001
                try:
                    from ..dgtf_native import policy as _np
                    _np.record_result(False, _root_native,
                                      error="%s: %s" % (type(exc).__name__,
                                                        str(exc)[:160]))
                except Exception:
                    pass
                return engine_result(self.name, ok=False, stop_reason="exception",
                                     attempts=[{"backend": "dgtf_native",
                                                "ok": False,
                                                "note": "%s: %s" % (type(exc).__name__,
                                                                   str(exc)[:200]),
                                                "ms": _now_ms(t0)}],
                                     ms=_now_ms(t0))
            if _cache_safe and out.get("ok"):
                try:
                    _cache.put(_cache_key, copy.deepcopy(out))
                except Exception:
                    pass
            try:
                from ..dgtf_native import policy as _np
                _np.record_result(bool(out.get("ok")), _root_native,
                                  elapsed_s=float(out.get("elapsed_s") or 0),
                                  error=str(out.get("error") or ""))
            except Exception:
                pass
        lanes = {}
        for entry, row in dict(out.get("results") or {}).items():
            art = dict((row or {}).get("artifacts") or {})
            out_text = str(art.get("synthesis") or art.get("decision")
                           or art.get("coverage") or "")[:4000]
            lanes[str(entry)] = _lane(str(entry),
                                      "done" if (row or {}).get("state", {}).get("status") == "done" else "error",
                                      out_text,
                                      summary="DGTF native " + str(entry))
        trace = list((out.get("layer_scheduler") or {}).get("trace") or [])
        frames = dict(out.get("frames") or {})
        meta = {"native": {"schema": out.get("schema"),
                           "status": out.get("status"),
                           "quality": out.get("quality") or {},
                           "cost_cny": out.get("cost_cny"),
                           "closure": out.get("closure") or {},
                           "cached": bool(out.get("cached")),
                           "cache": _cache.snapshot(),
                           "control_plane": out.get("control_plane"),
                           "schedule_trace": out.get("schedule_trace") or {},
                           "layer_scheduler": out.get("layer_scheduler") or {},
                           "frames": frames,
                           "budget": out.get("budget") or {},
                           "memory": out.get("memory") or {},
                           "contracts": {k: bool((out.get("results") or {}).get(k))
                                         for k in ("0", "1", "both", "all")}}}
        return engine_result(
            self.name, ok=bool(out.get("ok")), answer=str(out.get("answer") or ""),
            backend="dgtf_native",
            stop_reason=str(out.get("status") or ("ok" if out.get("ok") else "native_blocked")),
            lanes=lanes,
            attempts=[{"backend": "dgtf_native", "ok": bool(out.get("ok")),
                       "note": "native steps=%s status=%s error=%s" % (
                           out.get("steps"), out.get("status"),
                           str(out.get("error") or "")[:200]),
                       "ms": int(out.get("elapsed_s", 0) * 1000)}],
            evidence=[], tools=0, plan=dict(exec_plan.get("dispatch_plan") or {}),
            meta=meta, output=str(out.get("answer") or ""),
            events=[{"type": "arch_layer", "layer": str(x.get("layer")),
                     "status": "executed", "reason": str(x.get("action") or ""),
                     "summary": str(x.get("why") or "")[:300]}
                    for x in trace[-20:]],
            ms=_now_ms(t0))


class DryEngine:
    """演练：只证明链路通，不碰真实后端。"""
    name = "dry"

    def __init__(self, registry):
        self.registry = registry

    def run(self, exec_plan: dict, ctx: dict, emit=None) -> dict:
        from .. import backend_dispatch as bd
        t0 = time.time()
        req = dict(exec_plan.get("request") or {})
        task = str(req.get("task") or "")
        backend = self.registry.get("dry") if self.registry is not None else None
        if backend is None:
            return engine_result(self.name, ok=False, stop_reason="no_backend",
                                 ms=_now_ms(t0))
        r = backend.run(task, dict(ctx or {}), emit=emit)
        ans = str(getattr(r, "answer", "") or "")
        return engine_result(
            self.name, ok=bool(getattr(r, "ok", False)), answer=ans,
            backend="dry", stop_reason="ok" if getattr(r, "ok", False) else "all_failed",
            lanes={"1": _lane("1", "done" if getattr(r, "ok", False) else "error", ans),
                   "all": _lane("all", "done", "闭合：演练")},
            attempts=[{"backend": "dry", "ok": bool(getattr(r, "ok", False)),
                       "note": str(getattr(r, "note", "") or "")[:160],
                       "ms": _now_ms(t0)}],
            plan=dict(exec_plan.get("dispatch_plan") or {}),
            ms=_now_ms(t0))


def _make(name: str, registry):
    return {
        "backend_chain": BackendChainEngine,
        "agent_loop": AgentLoopEngine,
        "dgtf_engine": DGTFEngine,
        "kernel_engine": KernelEngine,
        "dgtf_native": DGTFNativeEngine,
        "dry": DryEngine,
    }.get(str(name), BackendChainEngine)(registry)


def run_engine(exec_plan: dict, registry, ctx: dict, emit=None) -> dict:
    """按 ExecPlan 选适配器；agent_loop/dgtf_engine 失败时降级到后端链。"""
    name = str(exec_plan.get("engine") or "backend_chain")
    if name not in contracts.ENGINE_NAMES:
        name = "backend_chain"
    primary = _make(name, registry)
    _gate = None
    if name == "dgtf_native":
        try:
            from ..dgtf_native.gate import gate as _native_gate
            _gate = _native_gate()
        except Exception:
            _gate = None
    if _gate is not None and not _gate.acquire():
        res = engine_result(name, ok=False,
                            stop_reason="native_gate_timeout",
                            attempts=[{"backend": "dgtf_native", "ok": False,
                                       "note": "native concurrency gate timeout",
                                       "ms": 0}],
                            meta={"native_gate": _gate.snapshot()}, ms=0)
    else:
        try:
            res = primary.run(exec_plan, dict(ctx or {}), emit=emit)
        finally:
            if _gate is not None:
                _gate.release()
        if _gate is not None:
            try:
                _gate.record_result(bool(res.get("ok")), int(res.get("ms") or 0))
            except Exception:
                pass
            try:
                res.setdefault("meta", {})["native_gate"] = _gate.snapshot()
            except Exception:
                pass
    if res.get("ok") or name == "backend_chain":
        return res
    chain = list((exec_plan.get("dispatch_plan") or {}).get("chain") or [])
    failed = str(res.get("backend") or "")
    fallback_chain = [x for x in chain if x and x != failed]
    if not fallback_chain:
        return res
    fb_plan = copy.deepcopy(exec_plan)
    fb_plan["engine"] = "backend_chain"
    fb_plan["dispatch_plan"] = dict(fb_plan.get("dispatch_plan") or {})
    fb_plan["dispatch_plan"]["chain"] = fallback_chain
    fb_plan["dispatch_plan"]["chosen"] = fallback_chain[0]
    fb = BackendChainEngine(registry).run(fb_plan, dict(ctx or {}), emit=emit)
    fb["attempts"] = list(res.get("attempts") or []) + list(fb.get("attempts") or [])
    fb["fallback_from"] = name
    return fb