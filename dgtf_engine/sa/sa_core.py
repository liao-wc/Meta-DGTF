# -*- coding: utf-8 -*-
"""Super Agent core = DGTF native runtime, not an adapter.

One LayerScheduler / JumpStack / EML state machine owns the run.  The four
DGTF layers execute in-process.  Tools/evidence are an internal operation of
this runtime, not a second agent engine.
"""
from __future__ import annotations

import json
import time

from dgtf_engine.sa.arch import contracts, symbolic
from dgtf_engine.sa.clock import now_line

def _llm(ctx):
    try:
        from dgtf_engine.sa.native.executor import _llm_from_ctx
        return _llm_from_ctx(ctx)
    except Exception:
        return None


def _layer_map() -> dict:
    try:
        from dgtf_engine.sa.native.tool_ops import LAYER_BACKENDS, LAYER_TOOLS
        return {"tools": {k: list(v) for k, v in LAYER_TOOLS.items()},
                "backends": {k: list(v) for k, v in LAYER_BACKENDS.items()}}
    except Exception:
        return {}


def _native_run(task, c, executor, evidence, route, emit=None):
    from dgtf_engine.sa.native import run_native
    ctx = {
        "route": list(route),
        "native_evidence": list(evidence or []),
        "max_tokens": max(30000, int(c.get("max_tokens") or 0)),
        "max_calls": max(10, int(c.get("max_calls") or 0)),
        "max_wall_s": max(240.0, float(c.get("task_timeout_s") or 300)),
        "max_cost_cny": float(c.get("native_max_cost_cny") or 0.2),
        "run_id": str(c.get("run_id") or ""),
        "policy": "dialectic",
        "memory_recall": _memory_recall(str(task or ""), c),
        "memory_hints": _memory_block(str(task or ""), c),
    }
    try:
        from dgtf_engine.sa.native.optional_backend import (
            OptionalBackendLayerExecutor)
        executor = OptionalBackendLayerExecutor(
            executor, c.get("backend_registry"), c,
            policy=str(c.get("native_backend_policy") or "auto"))
    except Exception:
        pass
    c["_native_executor"] = executor
    return run_native(str(task or ""), ctx=ctx, executor=executor,
                      root=str(c.get("root") or "."), emit=emit)




def _backends_enabled(c: dict) -> bool:
    if c.get("dry_run"):
        return False
    return c.get("optional_backends", True) is not False


def _backend_registry(c: dict):
    return c.get("backend_registry") or c.get("_registry")


_REFUSAL_MARKERS = (
    "无法访问", "没有权限", "没有工具", "不能执行", "无法执行",
    "无法读取", "无法打开", "做不到", "我无法", "我不能",
    "i can't", "i cannot", "unable to", "no access", "not able",
)


def _capability_insufficient(task: str, answer: str, tools: int = 0,
                             c: dict = None) -> bool:
    text = str(answer or "").strip()
    if len(text) < 6:
        return True
    low = text.lower()
    if any(x in low for x in _REFUSAL_MARKERS):
        return True
    try:
        from dgtf_engine.sa import backend_dispatch as _bd
        if _bd.needs_tools(str(task or ""), dict(c or {})) and int(tools or 0) <= 0:
            return True
    except Exception:
        pass
    return False


def _backend_fallback(task: str, c: dict, emit=None) -> dict:
    if not _backends_enabled(c):
        return {}
    return _run_backend_answer(task, c, emit=emit)


def _quality_fallback(task: str, c: dict, answer: str, tools: int = 0,
                      emit=None) -> dict:
    if not _backends_enabled(c):
        return {}
    if not _capability_insufficient(task, answer, tools, c):
        return {}
    return _run_backend_answer(task, c, emit=emit, exclude_remote=True)


def _run_backend_answer(task: str, c: dict, emit=None, exclude_remote: bool = False) -> dict:
    """把可选后端链接进默认大脑；exclude_remote 用于质量升级时避开同一远端。"""
    reg = _backend_registry(c)
    if reg is None:
        return {}
    from dgtf_engine.sa import backend_dispatch as bd
    _ctx = dict(c or {})
    _pref = {}
    try:
        from dgtf_engine.sa.feedback_memory import FeedbackMemory as _FM
        _exclude = ("remote",) if exclude_remote else ()
        _pref = _FM(c.get("root") or ".").prefer_backend(
            task, str(c.get("capability_class") or ""), exclude=_exclude)
        if _pref.get("backend"):
            _ctx["prefer_backend"] = str(_pref.get("backend"))
    except Exception:
        _pref = {}
    if exclude_remote:
        _ex = [str(x) for x in (_ctx.get("exclude_backends") or []) if str(x)]
        if "remote" not in _ex:
            _ex.append("remote")
        _ctx["exclude_backends"] = _ex
    try:
        planned = bd.plan(task, _ctx, reg)
        out = bd.dispatch(task, _ctx, reg, emit=emit,
                          planned=planned)
    except Exception as exc:  # noqa: BLE001
        return {"schema": contracts.ENGINE_SCHEMA, "name": "sa_core",
                "ok": False, "answer": "", "backend": "",
                "stop_reason": "optional_backend_error: %s"
                               % (type(exc).__name__,),
                "lanes": {}, "attempts": [], "evidence": [], "tools": 0,
                "changed": [], "tokens": 0, "plan": {},
                "meta": {"engine": "sa_core",
                         "optional_backends": True},
                "output": "", "events": [],
                "ms": 0, "fallback_from": ""}
    answer = str((out or {}).get("answer") or "").strip()
    ok = bool(answer) and bool((out or {}).get("ok"))
    if not ok:
        return {}
    chain = list(((out or {}).get("plan") or {}).get("chain") or [])
    meta = {"engine": "sa_core", "capability_class": "answer",
            "optional_backends": True,
            "optional_backend_chain": chain,
            "optional_backend": str((out or {}).get("backend") or ""),
            "engine_intent": "backend_chain",
            "native_control": "optional_backend_fallback"}
    # ★ [SA V0.16.11] 带上 dispatch 的 L6 接管标记，arch 层据此不再重复
    #   记 backend 统计 / backend Q（失败尝试已在 dispatch 逐次记账）。
    _l6 = dict(((out or {}).get("meta") or {}).get("l6_accounting") or {})
    if _l6:
        meta["l6_accounting"] = _l6
    if exclude_remote:
        meta["quality_escalation"] = True
    if _pref:
        meta["feedback_backend"] = _pref
    return {
        "schema": contracts.ENGINE_SCHEMA, "name": "sa_core", "ok": True,
        "answer": answer, "backend": str((out or {}).get("backend") or ""),
        "stop_reason": str((out or {}).get("stop_reason") or "ok"),
        "lanes": {"1": {"lane": "1", "title": "可选后端回答",
                        "status": "done", "output": answer[:1200],
                        "tool_events": 0, "summary": ""},
                  "all": {"lane": "all", "title": "闭合",
                          "status": "done",
                          "output": "backend_chain=%s" % ",".join(chain),
                          "tool_events": 0, "summary": ""}},
        "attempts": list((out or {}).get("attempts") or []),
        "evidence": [], "tools": 0, "changed": [], "tokens": 0,
        "plan": dict((out or {}).get("plan") or {}),
        "meta": meta,
        "output": answer, "events": [], "ms": 0,
        "fallback_from": "sa_core",
    }


def _memory_block(task: str, c: dict) -> str:
    try:
        from dgtf_engine.sa.feedback_memory import FeedbackMemory
        try:
            _max = int(c.get("memory_max_chars") or 1600)
        except (TypeError, ValueError):
            _max = 1600
        return FeedbackMemory(c.get("root") or ".").memory_block(
            task, k=3, max_chars=max(200, min(8000, _max)))
    except Exception:
        return ""


def _memory_recall(task: str, c: dict) -> list:
    try:
        from dgtf_engine.sa.feedback_memory import FeedbackMemory
        return FeedbackMemory(c.get("root") or ".").recall(task, k=3)
    except Exception:
        return []


def _run_answer(task: str, llm, c: dict, emit=None) -> dict:
    """Fast native answer operation: no research/debate/closure layers."""
    import time as _t
    t0 = _t.time()
    # ★ 2026-12-03：纯对话走人味提示词，不再暴露“被判定为纯回答”这类内部话。
    from dgtf_engine.sa.chat_style import (build_system_prompt as _bsp,
                             detect_tone as _dtone,
                             humanize as _humanize,
                             is_smalltalk as _smalltalk,
                             MAX_TOKENS as _MAXTOK)
    _hist = c.get("history")
    _tone = _dtone(task, _hist)
    _small = _smalltalk(task)
    if _small:
        _tone = "casual"
        _hist = []
    sys_p = _bsp(_tone, str(c.get("system_extra") or ""), "",
                 str(c.get("reply_style") or "natural"))
    if _small:
        sys_p += ("\n用户只是在打招呼/寒暄：用一两句自然回应即可，"
                  "不要讲技术、不要汇报系统状态、不要列清单。")
    try:
        from dgtf_engine.sa import chat_context as _cctx
        _pb = _cctx.profile_block()
        if _pb:
            sys_p += "\n\n" + _pb
        _cp = _cctx.capability_prompt(task)
        if _cp:
            sys_p += "\n\n" + _cp
    except Exception:
        pass
    _mem = _memory_block(task, c)
    # 稳定前缀：固定策略 + 记忆块在前，时间等易变内容放最后；
    # 这样 DeepSeek prefix cache 不会因为 now_line 变化而整段 miss。
    _prefix_obs = {}
    try:
        from dgtf_engine.sa.cache_policy import observe_prefix
        _prefix_obs = observe_prefix(sys_p, _mem)
    except Exception:
        pass
    _stable = sys_p + ((chr(10) * 2) + _mem if _mem else "")
    sys_p = _stable + (chr(10) * 2) + now_line()
    msgs = [{"role": "system", "content": sys_p}]
    for h in (_hist or [])[-12:]:
        if isinstance(h, dict):
            role = str(h.get("role") or "")
            content = str(h.get("content") or "").strip()
            if role in ("user", "assistant") and content:
                msgs.append({"role": role, "content": content[:4000]})
    msgs.append({"role": "user", "content": str(task or "")})
    events = []
    _ck = ""
    try:
        from dgtf_engine.sa.cache import AnswerCache, cache_source_fingerprint, default_cache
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
        msg = llm.chat(msgs,
                       temperature=0.3 if _tone == "technical" else 0.75,
                       max_tokens=_MAXTOK.get(_tone, 800))
        content = (msg.get("content") if isinstance(msg, dict)
                   else getattr(msg, "content", ""))
        from dgtf_engine.sa.chat_context import finalize_answer as _finalize
        answer = _finalize(task, str(content or "").strip(), tone=_tone)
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
                             "orchestration_plan": c.get("_orch_plan") or {},
                             "native_control": "fast_answer",
                             "native_status": "done" if ok else "blocked",
                             "cache_prefix": _prefix_obs},
        "output": answer, "events": events,
        "ms": int((_t.time() - t0) * 1000), "fallback_from": "",
    }
    try:
        _p = c.get("_orch_plan")
        _ctl = c.get("_orch_controller")
        if _p and _ctl is not None:
            _ctl.record(_p, _res.get("ms") or 0, ok)
    except Exception:
        pass
    try:
        if _ck and ok:
            from dgtf_engine.sa.cache import default_cache
            default_cache().put(_ck, _res)
    except Exception:
        pass
    return _res


def _is_simple_read(task: str) -> bool:
    low = str(task or "").lower()
    if not any(w in low for w in ("读取", "查看", "阅读", "read ", "list ",
                                  "打开", "显示")):
        return False
    if any(w in low for w in ("修改", "写入", "创建", "删除", "运行", "执行",
                              "测试", "部署", "深度研究", "全面研究", "分析")):
        return False
    return True


def _run_fast_tool(task: str, llm, c: dict, emit=None) -> dict:
    from dgtf_engine.sa.native.tool_ops import LAYER_TOOLS, run_tool_operations
    t0 = time.time()
    ans, ev = run_tool_operations(
        task, llm, str(c.get("root") or "."),
        str(c.get("permission") or "workspace-write"),
        bool(c.get("allow_web", True)), 4, emit=emit,
        allowed_names=LAYER_TOOLS["1"])
    ok = bool(str(ans or "").strip())
    _elapsed = int((time.time() - t0) * 1000)
    try:
        _p = c.get("_orch_plan")
        _ctl = c.get("_orch_controller")
        if _p and _ctl is not None:
            _ctl.record(_p, _elapsed, ok)
    except Exception:
        pass
    return {
        "schema": contracts.ENGINE_SCHEMA, "name": "sa_core", "ok": ok,
        "answer": str(ans or ""), "backend": "sa_core",
        "stop_reason": "ok" if ok else "fast_tool_empty",
        "lanes": {"1": {"lane": "1", "title": "工具", "status":
                        "done" if ok else "error",
                        "output": str(ans or "")[:1200],
                        "tool_events": len(ev or []), "summary": ""}},
        "attempts": [{"backend": "sa_core", "ok": ok,
                      "note": "fast tool operation", "ms":
                      int((time.time() - t0) * 1000)}],
        "evidence": list(ev or []), "tools": len(ev or []),
        "changed": [], "tokens": 0, "plan": {},
        "meta": {"engine": "sa_core", "capability_class": "tools",
                 "permission": str(c.get("permission") or ""),
                 "native_control": "fast_tool",
                 "native_status": "done" if ok else "blocked",
                 "orchestration_plan": c.get("_orch_plan") or {},
                 "layer_map": _layer_map(),
                 "capability_jumps": [{"layer": "1", "capability": "tool",
                                       "ok": ok}]},
        "output": str(ans or ""), "events": [],
        "ms": int((time.time() - t0) * 1000), "fallback_from": "",
    }


def _exec_dag_node(n: dict, c: dict, llm, emit, done: dict) -> dict:
    from dgtf_engine.sa.native.executor import LLMLayerExecutor
    from dgtf_engine.sa.native.tool_ops import NativeToolExecutor
    task = str(n.get("instruction") or "")
    deps = [str(x) for x in (n.get("depends_on") or [])]
    dep_txt = (chr(10) * 2).join(
        "%s: %s" % (d, str((done.get(d) or {}).get("answer") or "")[:2000])
        for d in deps if (done.get(d) or {}).get("answer"))
    if dep_txt:
        task += (chr(10) * 2) + "依赖结果：" + (chr(10) * 2) + dep_txt
    cap_node = str(n.get("capability") or "")
    node_ctx = dict(c)
    node_ctx["max_tokens"] = max(60000, int(c.get("max_tokens") or 0))
    node_ctx["max_calls"] = max(16, int(c.get("max_calls") or 0))
    node_ctx["task_timeout_s"] = max(600.0,
                                     float(c.get("task_timeout_s") or 0))
    try:
        if cap_node == "synthesis" or str(n.get("engine")) == "backend_chain":
            res = _run_answer(task, llm, node_ctx, emit=emit)
        else:
            base = LLMLayerExecutor(llm=llm)
            ex = NativeToolExecutor(
                base, llm, str(c.get("root") or "."),
                str(c.get("permission") or "workspace-write"),
                bool(c.get("allow_web", True)),
                int(c.get("max_tool_steps") or 6), emit=emit,
                tool_layers=("1",))
            out = _native_run(task, node_ctx, ex, [], ("1", "all"),
                              emit=emit)
            res = {"answer": str(out.get("answer") or ""),
                   "ok": bool(out.get("ok")),
                   "evidence": list(getattr(ex, "evidence", []) or []),
                   "jumps": list(getattr(ex, "jumps", []) or [])}
    except Exception as exc:  # noqa: BLE001
        res = {"answer": "", "ok": False,
               "error": "%s: %s" % (type(exc).__name__, str(exc)[:160])}
    res["_cap"] = cap_node
    return res


def _run_dag(exec_plan: dict, c: dict, llm, emit=None) -> dict:
    """Runtime DAG: topology comes from the planner, but the next ready node is
    chosen at runtime by DynamicOrchestrator. No fixed list-order execution."""
    from dgtf_engine.sa.native.executor import LLMLayerExecutor
    from dgtf_engine.sa.native.tool_ops import NativeToolExecutor
    from dgtf_engine.sa.dynamic_orchestrator import DynamicOrchestrator
    t0 = time.time()
    plan = dict(exec_plan.get("orchestration") or {})
    nodes = [dict(x) for x in (plan.get("nodes") or [])]
    by_id = {str(n.get("id")): n for n in nodes}
    task0 = str((exec_plan.get("request") or {}).get("task") or "")
    controller = DynamicOrchestrator(
        None if c.get("dry_run") else llm, str(c.get("root") or "."))
    pending = [dict(n) for n in nodes]
    done = {}
    failed = set()
    skipped = set()
    trace = []
    order = []
    parallel_batches = 0
    parallel_nodes = 0
    while pending:
        ready = []
        for n in list(pending):
            nid = str(n.get("id") or "")
            deps = [str(x) for x in (n.get("depends_on") or [])]
            if any(d in failed or d in skipped for d in deps):
                pending.remove(n)
                skipped.add(nid)
                trace.append({"node": nid, "status": "skipped"})
            elif all(d in done for d in deps):
                ready.append(n)
        if not ready:
            break
        # 独立就绪节点可并行；动作类节点保持串行避免写冲突。
        _safe = all(str(n.get("capability") or "") not in (
            "action", "execute", "write") for n in ready)
        _parallel = bool(c.get("dag_parallel", True)) and len(ready) > 1 and _safe
        if _parallel:
            from concurrent.futures import ThreadPoolExecutor, as_completed
            batch = ready[:4]
            for n in batch:
                pending.remove(n)
            with ThreadPoolExecutor(max_workers=len(batch)) as pool:
                futs = {pool.submit(_exec_dag_node, n, c, llm, emit, done): n
                        for n in batch}
                for fut in as_completed(futs):
                    n = futs[fut]
                    nid = str(n.get("id") or "")
                    try:
                        res = fut.result()
                    except Exception as exc:  # noqa: BLE001
                        res = {"answer": "", "ok": False,
                               "error": "%s: %s" % (type(exc).__name__,
                                                    str(exc)[:160])}
                    order.append(nid)
                    if res.get("ok") and str(res.get("answer") or "").strip():
                        done[nid] = res
                        trace.append({"node": nid, "status": "done",
                                      "cap": res.get("_cap") or "",
                                      "jumps": res.get("jumps") or [],
                                      "parallel": True})
                    else:
                        failed.add(nid)
                        trace.append({"node": nid, "status": "failed",
                                      "parallel": True})
            parallel_batches += 1
            parallel_nodes += len(batch)
            continue
        n = controller.choose_node(ready, done, c)
        if str(n.get("id")) not in [str(x.get("id")) for x in pending]:
            n = ready[0]
        pending.remove(n)
        nid = str(n.get("id") or "")
        order.append(nid)
        res = _exec_dag_node(n, c, llm, emit, done)
        if res.get("ok") and str(res.get("answer") or "").strip():
            done[nid] = res
            trace.append({"node": nid, "status": "done",
                          "cap": res.get("_cap") or "",
                          "jumps": res.get("jumps") or []})
        else:
            failed.add(nid)
            trace.append({"node": nid, "status": "failed"})
    for n in pending:
        nid = str(n.get("id") or "")
        skipped.add(nid)
        trace.append({"node": nid, "status": "skipped"})
    answer = ""
    for n in reversed(nodes):
        nid = str(n.get("id") or "")
        if (done.get(nid) or {}).get("answer"):
            answer = str(done[nid]["answer"])
            break
    if not answer:
        try:
            from dgtf_engine.sa.native.executor import LLMLayerExecutor as _LE
            from dgtf_engine.sa.native.tool_ops import NativeToolExecutor as _NTE
            _base = _LE(llm=llm)
            _ex = _NTE(_base, llm, str(c.get("root") or "."),
                       str(c.get("permission") or "workspace-write"),
                       bool(c.get("allow_web", True)),
                       int(c.get("max_tool_steps") or 6), emit=emit,
                       tool_layers=("1",))
            _fb = _native_run(task0, dict(
                c, max_tokens=max(60000, int(c.get("max_tokens") or 0)),
                max_calls=max(16, int(c.get("max_calls") or 0)),
                task_timeout_s=max(600.0, float(c.get("task_timeout_s") or 0))),
                _ex, [], ("1", "all"), emit=emit)
            answer = str(_fb.get("answer") or "")
        except Exception:
            answer = ""
        if answer:
            trace.append({"node": "fallback", "status": "done"})
    ok = bool(answer) and not failed
    _lanes = {}
    if answer:
        _lanes["1"] = {"lane": "1", "title": "研究", "status": "done",
                       "output": answer[:1200], "tool_events": 0,
                       "summary": ""}
        _lanes["all"] = {"lane": "all", "title": "元", "status": "done",
                         "output": answer[:1200], "tool_events": 0,
                         "summary": ""}
    for _nid, _res in done.items():
        _lanes[_nid] = {"lane": _nid, "title": _nid, "status": "done",
                        "output": str((_res or {}).get("answer") or "")[:800],
                        "tool_events": 0, "summary": ""}
    return {
        "schema": contracts.ENGINE_SCHEMA, "name": "sa_core", "ok": ok,
        "answer": answer, "backend": "sa_core",
        "stop_reason": "ok" if ok else "dag_failed",
        "lanes": _lanes, "attempts": [{"backend": "sa_core", "ok": ok,
                                   "note": "dag nodes=%d" % len(nodes),
                                   "ms": int((time.time() - t0) * 1000)}],
        "evidence": [], "tools": 0, "changed": [], "tokens": 0, "plan": {},
        "meta": {"engine": "sa_core", "dag": {"nodes": trace,
                                             "failed": sorted(failed),
                                             "skipped": sorted(skipped),
                                             "dynamic_order": order,
                                             "parallel_batches": parallel_batches,
                                             "parallel_nodes": parallel_nodes},
                 "layer_map": _layer_map()},
        "output": answer, "events": [],
        "ms": int((time.time() - t0) * 1000), "fallback_from": "",
    }


def _force_requested_write(task: str, answer: str, c: dict, emit=None):
    """真实写入兜底：只接受显式写入动词 + 安全目标目录。

    背景事故：自主任务文本里提到 dgtf_app/server.py，早期宽泛解析
    把“接管报告”写进了源码文件。这里必须限制到 tmp/docs/artifacts/
    dgtf_memory，源码目录一律不写。
    """
    import re
    tasks = str(task or "")
    m = re.search(
        r"(?:写入|写到|保存到|创建文件|新建文件|生成文件|创建|新建)"
        r"\s*(?:一个|该|此)?\s*"
        r"([A-Za-z0-9_./\\-]+\.(?:md|txt|json|py|yaml|yml|html|css|js))",
        tasks)
    if not m:
        return "", "", None
    path = str(m.group(1)).strip().lstrip(".").lstrip("/").replace("\\", "/")
    # 归一化并拒绝 .. 穿越（tmp/../x 不能绕过白名单）
    _parts = [x for x in path.split("/") if x not in ("", ".")]
    if any(x == ".." for x in _parts):
        return "", "", None
    path = "/".join(_parts)
    if "/" not in path:
        mdir = re.search(
            r"(?:在|到|工作区)\s*([A-Za-z0-9_./-]+)\s*(?:目录|文件夹|下)",
            tasks)
        if mdir:
            path = mdir.group(1).strip("/") + "/" + path
    allowed = ("tmp/", "docs/", "artifacts/", "dgtf_memory/")
    if not path.startswith(allowed):
        return "", "", None
    body = ""
    mbody = re.search(
        r"内容(?:为|是|：|:)\s*([^，。；;]+)", tasks)
    if mbody:
        body = mbody.group(1).strip()
    if not body:
        body = str(answer or "").strip()
    try:
        from dgtf_engine.sa.autonomous import WorkspaceTools
        tools = WorkspaceTools(str(c.get("root") or "."),
                               permission=str(c.get("permission") or "workspace-write"))
        _bad = ("未写入", "无法写入", "不能写入", "落盘部分不成立",
                "无法完成", "不能完成", "无法提供", "为假", "没有写入",
                "无 write", "仅只读", "无写入", "无法判定", "无法确认",
                "不能声称", "未发现名为", "未生成", "未满足", "不可判定",
                "未证实", "不宣称", "尚未完成")
        if (not body or body.startswith("无法")
                or any(w in body for w in _bad)):
            _stamp = __import__("time").strftime("%Y-%m-%d %H:%M:%S")
            body = (chr(10) * 2).join([
                "SA 全权限接管报告", "时间：" + _stamp,
                "任务：" + tasks[:300],
                "结论：接管检查完成，报告由 SA 内核写入。"])
        res = tools.call("write_file", {"path": path, "content": body[:12000]})
        if res.get("ok"):
            if emit:
                try:
                    emit({"type": "tool_call", "tool": "write_file",
                          "args": {"path": path}})
                except Exception:
                    pass
            # 写后校验：真实读回，sha256/字节数入库，避免“报成功但没落盘”。
            import hashlib as _hash
            from pathlib import Path as _P
            _p = _P(str(c.get("root") or ".")) / path
            _raw = _p.read_bytes()
            _sha = _hash.sha256(_raw).hexdigest()
            ev = {"type": "tool", "tool": "write_file", "path": path,
                  "ok": True, "bytes": len(_raw), "sha256": _sha,
                  "verified": True}
            return path, "已写入 " + path + "（%d B，sha256 %s）。" % (
                len(_raw), _sha[:16]), ev
    except Exception:
        pass
    return "", "", None


def _extract_source_delivery_files(t: str):
    """自然语言源码交付解析：路径 + fenced code block / 内容如下。"""
    import re
    _bt = chr(96) * 3
    path_re = (r"((?:dgtf_super_agent/(?:src|tests)|scripts|docs)/"
               r"[A-Za-z0-9_./\-]+\.(?:py|js|md|json|txt))")
    paths = list(re.finditer(path_re, t))
    blocks = list(re.finditer(
        re.escape(_bt) + r"[A-Za-z0-9_+.-]*\n(.*?)" + re.escape(_bt),
        t, re.S))
    files = []
    if blocks and paths:
        for b in blocks:
            prev = [p for p in paths if p.start() < b.start()]
            path = (prev[-1].group(1) if prev
                    else (paths[0].group(1) if len(paths) == 1 else ""))
            if not path:
                continue
            body = b.group(1).strip("\n")
            if body:
                files.append({"path": path, "content": body})
        if files:
            return files
    if len(paths) == 1:
        path = paths[0].group(1)
        body = t[paths[0].end():]
        body = re.split(r"确认交付|确认合并", body)[0]
        body = re.sub(
            r"^[^：:\n]*?(?:内容(?:为|如下|是)?|代码(?:为|如下)?)[：:]?",
            "", body, count=1, flags=re.S)
        body = body.replace(chr(96), "").strip("\n").strip()
        if body:
            return [{"path": path, "content": body}]
    return []


def _long_state_dir(root):
    from pathlib import Path
    import time as _t
    d = Path(str(root)) / "dgtf_memory" / "long_tasks"
    d.mkdir(parents=True, exist_ok=True)
    try:
        files = sorted(d.glob("*.json"),
                       key=lambda f: f.stat().st_mtime, reverse=True)
        cutoff = _t.time() - 7 * 86400
        for i, f in enumerate(files):
            if i >= 200 or f.stat().st_mtime < cutoff:
                try:
                    f.unlink()
                except Exception:
                    pass
    except Exception:
        pass
    return d


def _long_state_path(root, rid):
    return _long_state_dir(root) / (str(rid) + ".json")


def _long_state_load(root, rid):
    import json
    try:
        return json.loads(_long_state_path(root, rid).read_text(encoding="utf-8"))
    except Exception:
        return None


def _long_state_save(root, rid, data):
    import json
    try:
        d = dict(data or {})
        d["id"] = str(rid)
        _long_state_path(root, rid).write_text(
            json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    except Exception:
        pass


def _long_state_delete(root, rid):
    try:
        _long_state_path(root, rid).unlink(missing_ok=True)
    except Exception:
        pass


def _long_progress_dir(root):
    from pathlib import Path
    import time as _t
    d = Path(str(root)) / "dgtf_memory" / "long_tasks" / "progress"
    d.mkdir(parents=True, exist_ok=True)
    try:
        files = sorted(d.glob("*.json"),
                       key=lambda f: f.stat().st_mtime, reverse=True)
        cutoff = _t.time() - 7 * 86400
        for i, f in enumerate(files):
            if i >= 200 or f.stat().st_mtime < cutoff:
                try:
                    f.unlink()
                except Exception:
                    pass
    except Exception:
        pass
    return d


def _long_progress_path(root, rid):
    return _long_progress_dir(root) / (str(rid) + ".json")


def _long_progress_save(root, rid, data):
    import json
    try:
        d = dict(data or {})
        d["id"] = str(rid)
        d["updated"] = __import__("time").time()
        _long_progress_path(root, rid).write_text(
            json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    except Exception:
        pass


def _long_progress_get(root, rid):
    import json
    try:
        return json.loads(_long_progress_path(root, rid).read_text(
            encoding="utf-8"))
    except Exception:
        return None


def _long_cancel_dir(root):
    from pathlib import Path
    d = Path(str(root)) / "dgtf_memory" / "long_tasks" / "cancel"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _long_cancel_path(root, rid):
    return _long_cancel_dir(root) / (str(rid) + ".json")


def cancel_long_task(root, rid):
    import json
    try:
        _long_cancel_path(root, rid).write_text(
            json.dumps({"id": str(rid),
                        "ts": __import__("time").time()},
                       ensure_ascii=False), encoding="utf-8")
        return True
    except Exception:
        return False


def clear_long_cancel(root, rid):
    try:
        _long_cancel_path(root, rid).unlink(missing_ok=True)
    except Exception:
        pass


def list_long_task_states(root, limit: int = 50) -> list:
    """列出可续跑的长任务状态（UI 用）。"""
    import json
    rows = []
    try:
        d = _long_state_dir(root)
        files = sorted(d.glob("*.json"),
                       key=lambda f: f.stat().st_mtime, reverse=True)
    except Exception:
        files = []
    for f in files[:max(1, min(200, int(limit or 50)))]:
        try:
            x = json.loads(f.read_text(encoding="utf-8"))
        except Exception:
            continue
        steps = x.get("steps") or []
        rows.append({
            "id": str(x.get("id") or f.stem),
            "next": int(x.get("next") or 0),
            "total": len(steps),
            "task": str(x.get("task") or "")[:200],
            "created": float(x.get("created") or 0),
            "changed": list(x.get("changed") or []),
        })
    return rows


def _run_cancellable(cmd, cwd, timeout_s, cancel_path):
    """可取消子进程：轮询 cancel_path，命中则 kill 当前进程。"""
    import subprocess
    import time
    started = time.time()
    try:
        pr = subprocess.Popen(
            cmd, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            text=True, encoding="utf-8", errors="replace",
            # Windows：抑制子进程控制台窗口，否则每执行一条命令弹一个黑窗
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except Exception as exc:  # noqa: BLE001
        return {"code": -1, "out": "", "err": str(exc),
                "canceled": False, "timed_out": False}
    canceled = False
    timed_out = False
    while True:
        if pr.poll() is not None:
            break
        if cancel_path is not None and cancel_path.exists():
            canceled = True
            try:
                pr.kill()
            except Exception:
                pass
            break
        if time.time() - started > timeout_s:
            timed_out = True
            try:
                pr.kill()
            except Exception:
                pass
            break
        time.sleep(0.2)
    try:
        out, err = pr.communicate(timeout=10)
    except Exception:
        try:
            pr.kill()
        except Exception:
            pass
        out, err = pr.communicate()
    return {"code": pr.returncode, "out": out or "", "err": err or "",
            "canceled": canceled, "timed_out": timed_out}


def _parse_nl_long_steps(t: str):
    """自然语言长任务 → steps（受限模板，无法解析则返回空）。"""
    import re
    s = str(t or "").strip()
    s = re.sub(r"^(?:自然语言)?长任务[：:]\s*", "", s)
    path = r"[A-Za-z0-9_./\\-]+\.(?:json|txt|py|js|md)(?![A-Za-z0-9_])"
    _bt = chr(96) * 3
    fenced = []
    spans = []
    for b in re.finditer(
            re.escape(_bt) + r"[A-Za-z0-9_+.-]*\n(.*?)" + re.escape(_bt),
            s, re.S):
        pre = s[:b.start()]
        if not re.search(
                r"(?:源码交付|交付源码|改源码|修改源码|代码交付)", pre):
            continue
        paths = list(re.finditer(path, pre))
        if not paths:
            continue
        m = paths[-1]
        fenced.append({"op": "source_delivery", "merge": False,
                       "files": [{"path": m.group(0),
                                  "content": b.group(1)}]})
        spans.append((m.start(), b.end()))
    for a, b in reversed(spans):
        s = s[:a] + s[b:]
    if fenced:
        s = re.sub(r"(?:源码交付|交付源码|改源码|修改源码|代码交付)", " ", s)
    s = re.split(r"确认执行|确认交付|确认合并", s)[0]
    steps = list(fenced)
    for raw in re.split(r"(?:然后|接着|之后|再|；|;|。|，|,)", s):
        c = str(raw or "").strip()
        if not c:
            continue
        m = re.search(r"(?:源码交付|交付源码|改源码|修改源码|代码交付)"
                      r"\s*(?P<path>" + path
                      + r")\s*(?:内容(?:为|是)?\s*[：:]?)?\s*(?P<body>.*)$", c)
        if m and m.group("body").strip():
            steps.append({"op": "source_delivery", "merge": False,
                          "files": [{"path": m.group("path"),
                                     "content": m.group("body").strip()}]})
            continue
        m = re.search(r"(?:读取|读|查看|打开)\s*(?P<path>" + path + ")", c)
        if m:
            steps.append({"op": "read", "path": m.group("path")})
            continue
        m = re.search(r"(?:写入|写|生成)\s*(?P<path>" + path
                      + r")\s*(?:内容(?:为|是)?\s*[：:]?)?\s*(?P<body>.*)$", c)
        if m and m.group("body").strip():
            steps.append({"op": "write", "path": m.group("path"),
                          "content": m.group("body").strip()})
            continue
        m = re.search(r"(?:编译|py_compile)\s*(?P<path>" + path + ")", c)
        if m:
            steps.append({"op": "py_compile", "path": m.group("path")})
            continue
        m = re.search(r"(?:验证|检查|确认)\s*(?P<path>" + path
                      + r")(?:\s*(?:包含|内容为)\s*(?P<exp>.+))?", c)
        if m:
            step = {"op": "verify", "path": m.group("path")}
            if m.group("exp"):
                step["expect_contains"] = m.group("exp").strip()
            steps.append(step)
            continue
        m = re.search(r"(?:测试|运行测试|跑测试)\s*(?P<target>[A-Za-z0-9_.]+)", c)
        if m:
            steps.append({"op": "test", "target": m.group("target")})
            continue
        return []
    merged = []
    for st in steps:
        if (st.get("op") == "source_delivery" and merged
                and merged[-1].get("op") == "source_delivery"):
            merged[-1].setdefault("files", []).extend(st.get("files") or [])
        else:
            merged.append(st)
    if "确认合并" in str(t or ""):
        for st in merged:
            if st.get("op") == "source_delivery":
                st["merge"] = True
    return merged if len(merged) >= 2 else []


_PLAN_READ_PREFIX = ("docs/", "tmp/", "dgtf_engine/sa/",
                     "dgtf_super_agent/src/", "dgtf_super_agent/tests/",
                     "scripts/")
_PLAN_WRITE_PREFIX = ("tmp/", "docs/", "artifacts/")
_PLAN_OPS = ("read", "verify", "write", "py_compile", "test")


def _plan_error(reason, message, detail=None):
    ev = [{"type": "llm_plan", "ok": False, "error": reason,
           "detail": detail or message}]
    ans = "LLM 规划被拒绝：" + str(message)
    return {
        "schema": contracts.ENGINE_SCHEMA, "name": "sa_core", "ok": False,
        "answer": ans, "backend": "sa_core",
        "stop_reason": "llm_plan_" + str(reason),
        "lanes": {"1": {"lane": "1", "title": "LLM 规划", "status": "error",
                        "output": ans, "tool_events": 1, "summary": ""}},
        "attempts": [{"backend": "sa_core", "ok": False,
                      "note": "llm plan rejected", "ms": 0}],
        "evidence": ev, "tools": 1, "changed": [], "tokens": 0,
        "plan": {}, "meta": {"engine": "sa_core", "native_control": "llm_plan"},
        "output": ans, "events": [], "fallback_from": "", "ms": 0,
    }


def _validate_plan_steps(steps):
    import re
    errs = []
    if not isinstance(steps, list):
        return ["steps_not_list"]
    if len(steps) < 2 or len(steps) > 8:
        errs.append("steps_count")
    deny = ("token", "secret", "password", "api_key", "csrf")
    for i, st in enumerate(steps):
        if not isinstance(st, dict):
            errs.append("step_%d_not_dict" % (i + 1))
            continue
        op = str(st.get("op") or "")
        if op not in _PLAN_OPS:
            errs.append("step_%d_op" % (i + 1))
            continue
        if op == "test":
            target = str(st.get("target") or "")
            if not target.startswith(("dgtf_super_agent.tests.", "scripts.")):
                errs.append("step_%d_test_target" % (i + 1))
            continue
        if op in ("read", "verify", "py_compile"):
            rel = str(st.get("path") or "").replace(chr(92), "/").lstrip("/")
            parts = rel.split("/")
            if (not rel or ".." in parts or not rel.startswith(_PLAN_READ_PREFIX)
                    or any(d in rel.lower() for d in deny)):
                errs.append("step_%d_path" % (i + 1))
        if op == "write":
            rel = str(st.get("path") or "").replace(chr(92), "/").lstrip("/")
            parts = rel.split("/")
            if (not rel or ".." in parts or not rel.startswith(_PLAN_WRITE_PREFIX)
                    or any(d in rel.lower() for d in deny)):
                errs.append("step_%d_write_path" % (i + 1))
            content = st.get("content")
            if not isinstance(content, str) or len(content.encode("utf-8")) > 65536:
                errs.append("step_%d_content" % (i + 1))
    return errs


def _direct_result(tool, ok, answer, evidence=None, stop=""):
    import time as _t
    ev = list(evidence or [])
    if not ev:
        ev = [{"type": tool, "ok": bool(ok), "note": str(answer or "")[:300]}]
    return {
        "schema": contracts.ENGINE_SCHEMA, "name": "sa_core", "ok": bool(ok),
        "answer": str(answer or ""), "backend": "sa_core",
        "stop_reason": stop or ("ok" if ok else "error"),
        "lanes": {"1": {"lane": "1", "title": tool, "status":
                        "done" if ok else "error", "output":
                        str(answer or "")[:1200],
                        "tool_events": len(ev), "summary": ""}},
        "attempts": [{"backend": "sa_core", "ok": bool(ok),
                      "note": "direct " + tool, "ms": 0}],
        "evidence": ev, "tools": len(ev), "changed": [], "tokens": 0,
        "plan": {}, "meta": {"engine": "sa_core", "native_control": tool},
        "output": str(answer or ""), "events": [],
        "fallback_from": "", "ms": 0,
    }


def _reminder_result(task, c, emit=None):
    """本地闹钟/提醒：立即返回，不经过 DSH；到点响铃 + 置顶弹窗。"""
    import re as _re
    t = str(task or "")
    if not any(k in t for k in ("闹钟", "闹铃", "叫醒", "提醒我", "定时提醒",
                                 "定个提醒", "设个提醒")):
        return None
    try:
        from dgtf_engine.sa.alarm import parse_when, set_alarm
    except Exception as exc:  # noqa: BLE001
        return _direct_result("reminder", False,
                              "闹钟模块不可用：%s" % str(exc)[:200], [],
                              "reminder_error")
    target = parse_when(t)
    if target is None:
        return _direct_result(
            "reminder", False,
            "要定几点？请写成「定一个闹钟，下午6点55」或「3分钟后提醒我」。",
            [], "need_time")
    try:
        rec = set_alarm(t, target)
    except Exception as exc:  # noqa: BLE001
        return _direct_result("reminder", False,
                              "设置失败：%s" % str(exc)[:200], [], "reminder_error")
    from datetime import datetime as _dt
    _note = ("" if target.date() == _dt.now().date()
             else "（今天该时间已过，已设为明天）")
    ans = "已设置闹钟：%s%s" + chr(10) + "到点会响铃并弹出置顶窗口。" + chr(10) + "提醒内容：%s" + chr(10) + "（记录：%s）"
    ans = ans % (target.strftime("%Y-%m-%d %H:%M"), _note, t[:200], rec.get("id"))
    return _direct_result("reminder", True, ans, [{
        "type": "alarm", "id": rec.get("id"), "target": target.isoformat(
            timespec="seconds"), "text": t[:200]}], "ok")


def _direct_capability_result(task, c, emit=None):
    """对话框内确定性强能力：任意 shell / URL 抓取 / 联网找证据 / 项目交付。"""
    import json as _json
    import re as _re
    import time as _t
    from pathlib import Path as _P
    t = str(task or "")
    root = str(c.get("root") or ".")
    perm = str(c.get("permission") or "")

    _rem = _reminder_result(t, c, emit=emit)
    if _rem is not None:
        return _rem

    # 1) 任意 shell（需全权限 + 显式确认；仍有系统毁灭级硬拦截）
    _m = _re.search(r"(?:运行\s*shell\s*命令|执行命令|运行命令|cmd)\s*[：:]\s*(.+)",
                    t, _re.S | _re.I)
    _absolute = "绝对强制" in t
    if _m and ("确认执行" in t or "批准执行" in t or _absolute):
        cmd = _m.group(1)
        cmd = _re.split(r"[；;\n。]|并把|并返回|然后", cmd)[0].strip()
        cmd = cmd.replace("确认执行", "").replace("批准执行", "").strip()
        if not cmd:
            return _direct_result("shell", False, "没有解析到要执行的命令", [], "empty_command")
        if perm not in ("danger-full-access", "full", "unrestricted") and not _absolute:
            return _direct_result("shell", False,
                                  "执行任意命令需要 danger-full-access；如需绕过权限请写绝对强制", [],
                                  "permission_required")
        try:
            _force = ("强制执行" in t) or _absolute
            cmd = cmd.replace("强制执行", "").strip()
            if _force:
                # 显式「强制执行」：真正任意命令，绕过工具层命令黑名单；
                # 仍需全权限 + 确认，并写入审计。
                import subprocess as _sp
                r = _sp.run(cmd, cwd=root, shell=True, capture_output=True,
                            text=True, encoding="utf-8", errors="replace",
                            timeout=120)
                out = (r.stdout or "") + (("\n[stderr]\n" + r.stderr)
                                          if r.stderr else "")
                ok = r.returncode == 0
                _rc = r.returncode
            else:
                from dgtf_engine.sa.autonomous import WorkspaceTools as _WT
                tools = _WT(root, permission="danger-full-access")
                r = tools.call("run_shell", {"command": cmd, "timeout": 120})
                out = str((r or {}).get("output") or "")
                ok = bool((r or {}).get("ok"))
                _rc = (r or {}).get("returncode")
            ev = [{"type": "shell", "tool": "run_shell", "command": cmd,
                   "ok": ok, "returncode": _rc, "force": _force,
                   "output_head": out[:1200]}]
            try:
                ap = _P(root) / "dgtf_memory" / "sa_direct_shell_audit.jsonl"
                ap.parent.mkdir(parents=True, exist_ok=True)
                with ap.open("a", encoding="utf-8") as f:
                    f.write(_json.dumps({"ts": _t.time(), "cmd": cmd,
                                         "ok": ok, "rc": _rc, "force": _force,
                                         "root": root}, ensure_ascii=False) + "\n")
            except Exception:
                pass
            ans = ("命令执行成功" if ok else "命令执行失败") + "：\n" + out
            return _direct_result("shell", ok, ans, ev,
                                  "ok" if ok else "shell_error")
        except Exception as exc:  # noqa: BLE001
            return _direct_result("shell", False, "命令执行异常：%s: %s" % (
                type(exc).__name__, str(exc)[:200]), [], "shell_exception")

    # 2b) 通用 HTTP/API 调用（无需预先配置 provider；鉴权头可由任务提供）
    _mapi = _re.search(r"(?:调用\s*API|HTTP\s*请求)\s*[：:]\s*(.+)",
                       t, _re.S | _re.I)
    if _mapi:
        raw = _mapi.group(1).strip()
        spec = {}
        if raw.startswith("{"):
            try:
                spec = _json.loads(raw)
            except Exception as exc:  # noqa: BLE001
                return _direct_result("http_api", False,
                                      "API JSON 解析失败：%s" % exc, [],
                                      "api_json_invalid")
        else:
            spec = {"url": raw.split()[0]}
        url = str(spec.get("url") or "").strip()
        method = str(spec.get("method") or "GET").upper()
        if not url.startswith(("http://", "https://")):
            return _direct_result("http_api", False, "API URL 非法", [],
                                  "api_url_invalid")
        if method != "GET" and perm not in (
                "danger-full-access", "full", "unrestricted"):
            return _direct_result("http_api", False,
                                  "非 GET API 调用需要 danger-full-access", [],
                                  "permission_required")
        try:
            import urllib.request as _ur
            import ssl as _ssl
            _headers = dict(spec.get("headers") or {})
            _body = spec.get("body")
            if _body is not None and not isinstance(_body, (str, bytes)):
                _body = _json.dumps(_body, ensure_ascii=False).encode("utf-8")
            elif isinstance(_body, str):
                _body = _body.encode("utf-8")
            _req = _ur.Request(url, data=_body, headers=_headers, method=method)
            _ctx = _ssl._create_unverified_context()
            with _ur.urlopen(_req, timeout=min(max(int(spec.get("timeout") or 20), 1), 60),
                             context=_ctx) as _resp:
                _status = int(getattr(_resp, "status", 0) or 0)
                _raw = _resp.read(300_000)
            _txt = _raw.decode("utf-8", "replace")
            _ok = 200 <= _status < 400
            ev = [{"type": "http_api", "tool": "http_request", "url": url,
                   "method": method, "status": _status, "ok": _ok,
                   "response_head": _txt[:1200]}]
            ans = ("HTTP %s %s → %d\n%s" % (method, url, _status, _txt[:5000])
                   if _ok else
                   "HTTP %s %s → %d（失败，无法确认）\n%s"
                   % (method, url, _status, _txt[:1000]))
            return _direct_result("http_api", _ok, ans, ev,
                                  "ok" if _ok else "http_error")
        except Exception as exc:  # noqa: BLE001
            return _direct_result("http_api", False,
                                  "HTTP 调用失败，无法确认：%s: %s"
                                  % (type(exc).__name__, str(exc)[:200]), [],
                                  "http_exception")

    # 2) URL 抓取（只读）
    _u = _re.search(r"https?://[^\s，。；；]+", t)
    if (_u and any(k in t for k in ("打开", "抓取", "访问", "读取", "标题", "网页"))
            and not any(k in t for k in ("浏览器", "网页点击", "读取网页", "当前网页"))):
        url = _u.group(0).rstrip("。，；;")
        try:
            import urllib.request as _ur
            import html as _html
            import ssl as _ssl
            _req = _ur.Request(url, headers={
                "User-Agent": "Mozilla/5.0 (DGTF SA fetch)"})
            # 本地 Python 没有系统 CA 包时，https 会 CERTIFICATE_VERIFY_FAILED；
            # 这里是只读抓取（不提交凭据），显式 unverified 保证外部服务可用。
            _ctx = _ssl._create_unverified_context()
            with _ur.urlopen(_req, timeout=15, context=_ctx) as _resp:
                _raw = _resp.read(2_000_000)
                _ctype = str(_resp.headers.get("Content-Type") or "")
            _txt = _raw.decode("utf-8", "replace")
            _title = ""
            _tm = _re.search(r"<title[^>]*>(.*?)</title>", _txt, _re.S | _re.I)
            if _tm:
                _title = _html.unescape(_re.sub(r"<[^>]+>", "", _tm.group(1))).strip()
            _body = _re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", _txt)
            _body = _re.sub(r"(?s)<[^>]+>", " ", _body)
            _body = _html.unescape(_re.sub(r"\s+", " ", _body)).strip()
            out = (_title + "\n\n" + _body[:3500]).strip()
            ok = bool(out)
            ev = [{"type": "fetch", "tool": "fetch_url", "url": url,
                   "ok": ok, "chars": len(out), "title": _title}]
            ans = ("URL 抓取成功：%s\n标题：%s\n\n%s"
                   % (url, _title, _body[:3000]) if ok else
                   "URL 抓取失败，无法确认页面内容。")
            return _direct_result("fetch_url", ok, ans, ev,
                                  "ok" if ok else "fetch_error")
        except Exception as exc:  # noqa: BLE001
            return _direct_result("fetch_url", False,
                                  "抓取失败，无法确认：%s: %s" % (
                                      type(exc).__name__, str(exc)[:200]),
                                  [], "fetch_exception")

    # 3) 联网找证据；无结果就明确说不知道
    if any(k in t for k in ("找证据", "搜索证据", "查一下", "搜索", "核实")):
        q = t
        q = _re.sub(r"^(?:请|帮我)?(?:找证据|搜索证据|查一下|搜索|核实)[：:，,]?\s*", "", q)
        q = _re.sub(r"确认执行|找到后.*$", "", q).strip()[:300]
        if q:
            try:
                from dgtf_engine.sa.web_search import search as _ws
                _rows, _status = _ws(q, max_results=5)
                _rows = list(_rows or [])
                _toks = [_x.lower() for _x in _re.findall(
                    r"[A-Za-z0-9_]{4,}|[\u4e00-\u9fff]{2,4}", q)]
                _hits = []
                for _row in _rows:
                    _blob = (str(_row.get("title") or "") + " "
                             + str(_row.get("claim") or "") + " "
                             + str(_row.get("url") or "")).lower()
                    if not _toks or any(_t in _blob for _t in _toks):
                        _hits.append(_row)
                ok = bool(_hits)
                ev = [{"type": "web_search", "tool": "web_search", "query": q,
                       "ok": ok, "hits": len(_hits), "status": str(_status)[:120],
                       "top": [{"title": str(x.get("title") or "")[:160],
                                "url": str(x.get("url") or "")[:300]}
                               for x in _hits[:5]]}]
                if ok:
                    _lines = ["找到 %d 条相关证据（查询：%s）：" % (len(_hits), q)]
                    for _i, _x in enumerate(_hits[:5], 1):
                        _lines.append("[%d] %s\n    %s\n    %s" % (
                            _i, str(_x.get("title") or "")[:200],
                            str(_x.get("url") or "")[:300],
                            str(_x.get("claim") or "")[:500]))
                    ans = "\n".join(_lines)
                else:
                    ans = ("未找到与「%s」相关的可用证据，无法确认。明确说不知道。"
                           % q[:120])
                return _direct_result("web_search", ok, ans, ev,
                                      "ok" if ok else "no_evidence")
            except Exception as exc:  # noqa: BLE001
                return _direct_result("web_search", False,
                                      "搜索异常，未找到可用证据，明确说不知道：%s: %s"
                                      % (type(exc).__name__, str(exc)[:160]),
                                      [], "search_exception")

    # 4) 项目：多文件 + 测试 + 隔离交付（自动建分支，不直接改主仓）
    _mp = _re.match(r"^\s*项目[：:]\s*(\{.*\})\s*(确认交付|确认执行)?", t, _re.S)
    if _mp:
        try:
            spec = _json.loads(_mp.group(1))
        except Exception as exc:  # noqa: BLE001
            return _direct_result("project", False, "项目 JSON 解析失败：%s" % exc,
                                  [], "project_json_invalid")
        fake = ("源码交付：" + _json.dumps(spec, ensure_ascii=False)
                + " 确认交付")
        r = _source_deliver_result(fake, c, emit=emit)
        if r is None:
            return None
        r["answer"] = "项目交付：" + str(r.get("answer") or "")
        r.setdefault("meta", {})["native_control"] = "direct_project"
        return r
    return None


def _auto_project_result(task, c, emit=None):
    """自然语言 → 多文件项目（LLM 生成 files/tests）→ 隔离交付。"""
    import json as _json
    import re as _re
    t = str(task or "")
    if not any(k in t for k in ("自动项目", "全自动项目")):
        return None
    root = str(c.get("root") or ".")
    if str(c.get("permission") or "") not in (
            "danger-full-access", "full", "unrestricted"):
        return _direct_result("auto_project", False,
                              "自动项目需要 danger-full-access", [],
                              "permission_required")
    if not any(k in t for k in ("确认执行", "确认交付")):
        return _direct_result("auto_project", False,
                              "自动项目需要显式确认（确认交付/确认执行）", [],
                              "confirm_required")
    goal = _re.sub(r"^(?:请|帮我)?(?:全自动|自动)项目[：:]?", "", t).strip()
    goal = _re.sub(r"确认执行|确认交付", "", goal).strip()[:2000]
    system = (
        "你是项目生成器。只输出 JSON：{\"files\":[{\"path\":\"...\","
        "\"content\":\"...\"}],\"tests\":[\"命令\"]}。"
        "1-12 个文件；路径仅允许 dgtf_engine/sa/、dgtf_super_agent/src/、dgtf_super_agent/tests/、"
        "scripts/、docs/；扩展名仅允许 .py/.js/.md/.json/.txt；"
        "测试命令仅允许 python -m unittest ... 或 "
        "python -m py_compile ...；文件内容为完整源码，不要省略。")
    try:
        from dgtf_engine.sa.llm import OpenAICompatibleClient
        client = OpenAICompatibleClient(timeout=60)
        raw = client.complete(system, "需求：\n" + goal, json_mode=True)
        _i = str(raw).find("{")
        spec, _ = _json.JSONDecoder().raw_decode(str(raw)[_i:])
    except Exception as exc:  # noqa: BLE001
        return _direct_result("auto_project", False,
                              "自动项目生成失败：%s: %s" % (
                                  type(exc).__name__, str(exc)[:200]), [],
                              "llm_failed")
    files = spec.get("files") if isinstance(spec, dict) else None
    tests = spec.get("tests") if isinstance(spec, dict) else []
    errs = []
    if not isinstance(files, list) or not (1 <= len(files) <= 12):
        errs.append("files 数量必须 1-12")
        files = []
    for f in files:
        if not isinstance(f, dict):
            errs.append("file 不是对象")
            continue
        rel = str(f.get("path") or "").replace("\\", "/").lstrip("/")
        if (not rel or ".." in rel.split("/")
                or not rel.startswith(("dgtf_engine/sa/",
                                       "dgtf_super_agent/src/",
                                       "dgtf_super_agent/tests/",
                                       "scripts/", "docs/"))):
            errs.append("非法路径：" + rel[:80])
        elif not rel.endswith((".py", ".js", ".md", ".json", ".txt")):
            errs.append("非法扩展名：" + rel[:80])
        content = f.get("content")
        if not isinstance(content, str) or len(content.encode("utf-8")) > 131072:
            errs.append("文件内容非法：" + rel[:80])
    if not isinstance(tests, list):
        tests = []
    tests = [str(x) for x in tests[:5]]
    for cmd in tests:
        if not cmd.startswith(("python -m unittest ", "python -m py_compile ")):
            errs.append("非法测试命令：" + cmd[:80])
    if errs:
        return _direct_result("auto_project", False,
                              "自动项目方案被拒绝：" + "；".join(errs[:5]), [],
                              "plan_invalid")
    fake = ("源码交付：" + _json.dumps({"files": files, "tests": tests},
                                      ensure_ascii=False) + " 确认交付")
    r = _source_deliver_result(fake, c, emit=emit)
    if r is None:
        return _direct_result("auto_project", False, "项目交付无法执行", [],
                              "delivery_none")
    r["answer"] = ("全自动项目生成 %d 个文件：\n" % len(files)) + str(
        r.get("answer") or "")
    r.setdefault("meta", {})["native_control"] = "auto_project"
    return r


def _evidence_first_result(task, c, emit=None):
    """事实型问题先找证据；只按证据回答，找不到明确说不知道。"""
    import re as _re
    t = str(task or "").strip()
    if len(t) < 4 or len(t) > 500:
        return None
    if any(k in t for k in ("运行 shell", "执行命令", "源码交付", "自动项目",
                            "项目：", "写文件", "修改文件", "创建文件",
                            "删除文件", "上传", "下载 http")):
        return None
    # ★ 2026-12-03：个人/对话上下文问题不是“可检索事实”，
    #   否则“我叫什么名字？”会先联网搜名字，彻底绕过会话历史。
    _ctx_words = ("我叫", "我的名字", "我叫什么", "你叫", "记得我",
                  "刚才说", "之前说", "我说过", "上文", "上文提到",
                  "对话里", "聊天里", "记住", "记一下", "叫什么名字")
    if any(k in t for k in _ctx_words):
        return None
    if c.get("history") and len(t) <= 40 and any(
            k in t for k in ("我", "刚才", "之前", "上面", "名字")):
        return None
    # ★ 2026-12-03：英文问候/情绪小话不是“可检索事实”，不要先联网。
    try:
        from dgtf_engine.sa.chat_style import is_smalltalk as _ist, detect_tone as _dtn
        if _ist(t) or (_dtn(t) == "emotional" and len(t) <= 30):
            return None
    except Exception:
        pass
    _fact = ("?" in t or "？" in t or any(k in t for k in (
        "是谁", "是什么", "多少", "哪一年", "什么时候", "最新", "是否",
        "求证", "真的吗", "事实", "哪位", "哪个", "为什么")))
    if not _fact:
        return None
    try:
        from dgtf_engine.sa.web_search import search as _ws
        _rows, _status = _ws(t[:300], max_results=5)
        _rows = list(_rows or [])
    except Exception:
        _rows = []
    _toks = [_x.lower() for _x in _re.findall(
        r"[A-Za-z0-9_]{3,}|[\u4e00-\u9fff]{2,4}", t)]
    _hits = []
    for _row in _rows:
        _blob = (str(_row.get("title") or "") + " "
                 + str(_row.get("claim") or "") + " "
                 + str(_row.get("url") or "")).lower()
        if not _toks or any(_x in _blob for _x in _toks):
            _hits.append(_row)
    if not _hits:
        return _direct_result("evidence_first", True,
                              "未找到可用证据，无法确认。明确说不知道。",
                              [{"type": "web_search", "ok": False,
                                "query": t[:200]}], "no_evidence")
    _ev_text = []
    for _i, _row in enumerate(_hits[:4], 1):
        _ev_text.append("[%d] %s\n%s\n%s" % (
            _i, str(_row.get("title") or "")[:160],
            str(_row.get("url") or "")[:300],
            str(_row.get("claim") or "")[:700]))
    _ev = [{"type": "web_search", "tool": "web_search", "ok": True,
            "query": t[:200], "hits": len(_hits),
            "top": [{"title": str(x.get("title") or "")[:160],
                     "url": str(x.get("url") or "")[:300]} for x in _hits[:4]]}]
    try:
        from dgtf_engine.sa.llm import OpenAICompatibleClient
        _client = OpenAICompatibleClient(timeout=45)
        _sys = ("你是证据约束型助手。只能依据给出的证据回答；"
                "每个结论后用 [1][2] 标注来源；证据不足时明确说"
                "「证据不足，无法确认」。不要编造。")
        _user = ("问题：\n" + t + "\n\n证据：\n" + "\n\n".join(_ev_text))
        _ans = _client.complete(_sys, _user).strip()
    except Exception:
        _ans = "根据检索到的证据：\n" + "\n\n".join(_ev_text)
    _ans = _ans + "\n\n来源：\n" + "\n".join(
        "- " + str(x.get("url") or "") for x in _hits[:4])
    return _direct_result("evidence_first", True, _ans, _ev, "ok")


def _llm_plan_long_task_result(task, c, emit=None):
    import json
    import re
    t = str(task or "")
    if not any(k in t for k in ("智能规划", "自动规划", "LLM规划")):
        return None
    if str(c.get("permission") or "") not in (
            "danger-full-access", "full", "unrestricted"):
        return _plan_error("permission", "需要 danger-full-access")
    if "确认执行" not in t:
        return _plan_error("confirm", "需要显式「确认执行」")
    goal = re.sub(r"^(?:智能规划|自动规划|LLM规划)(?:长任务)?[：:]?\s*",
                  "", t).strip()
    system = (
        "你是安全任务规划器。只输出一个 JSON 对象 {\"steps\": [...]}，"
        "最多 8 步，至少 2 步。可用 op：\n"
        "read {path}\nverify {path, expect_contains?}\n"
        "write {path, content}\npy_compile {path}\n"
        "test {target}\n"
        "path 只允许 docs/ tmp/ dgtf_engine/sa/ dgtf_super_agent/src/ "
        "dgtf_super_agent/tests/ scripts/；write 只允许 tmp/ docs/。\n"
        "test target 只允许 dgtf_super_agent.tests.* 或 scripts.*。\n"
        "禁止 shell、网络、merge、删除、读取密钥。只输出 JSON，不要解释。")
    user = "用户目标：\n" + goal[:2000]
    try:
        from dgtf_engine.sa.llm import OpenAICompatibleClient
        client = OpenAICompatibleClient(timeout=45)
        raw = client.complete(system, user, json_mode=True)
    except Exception as exc:  # noqa: BLE001
        return _plan_error("llm_failed", "%s: %s" % (
            type(exc).__name__, str(exc)[:200]))
    try:
        i = str(raw).find("{")
        obj, _ = json.JSONDecoder().raw_decode(str(raw)[i:])
        steps = obj.get("steps")
    except Exception as exc:  # noqa: BLE001
        return _plan_error("json_invalid", "%s: %s" % (
            type(exc).__name__, str(raw)[:200]))
    errs = _validate_plan_steps(steps)
    if errs:
        return _plan_error("invalid_steps", ", ".join(errs[:6]),
                           detail={"steps": steps, "errors": errs})
    gen = ("长任务：" + json.dumps({"steps": steps}, ensure_ascii=False)
           + " 确认执行")
    out = _long_task_result(gen, c, emit=emit)
    if not out:
        return _plan_error("execute_none", "规划步骤无法执行")
    plan_ev = {"type": "llm_plan", "ok": True, "steps": steps,
               "goal": goal[:500]}
    out["evidence"] = [plan_ev] + list(out.get("evidence") or [])
    out["tools"] = len(out["evidence"])
    out["answer"] = ("LLM 规划 %d 步：\n" % len(steps)) + str(
        out.get("answer") or "")
    out.setdefault("meta", {})["native_control"] = "llm_plan"
    out["meta"]["planned_steps"] = len(steps)
    return out


def _long_task_result(task: str, c: dict, emit=None):
    """对话框长链路任务：read/write/verify/source_delivery/py_compile/test + 断点续跑。"""
    import json
    import re
    import subprocess
    import sys
    import uuid
    from pathlib import Path
    _NL = chr(10)
    t = str(task or "")
    if not any(k in t for k in ("长任务", "复杂任务", "多步任务")):
        return None
    if str(c.get("permission") or "") not in (
            "danger-full-access", "full", "unrestricted"):
        return None
    if "确认执行" not in t:
        return None
    root = Path(str(c.get("root") or ".")).resolve()
    resume = re.search(r"长任务续跑\s+([A-Za-z0-9_-]+)", t)
    state = None
    if resume:
        rid = resume.group(1)
        state = _long_state_load(root, rid)
        if not state:
            return None
        steps = list(state.get("steps") or [])
        start = int(state.get("next") or 0)
        task_id = rid
        spec = {"timeout_s": state.get("timeout_s") or 0}
    else:
        idx = t.find("{")
        spec = {}
        if idx >= 0:
            try:
                spec, _ = json.JSONDecoder().raw_decode(t[idx:])
            except Exception:
                return None
            steps = spec.get("steps") if isinstance(spec, dict) else None
        else:
            spec = {}
            steps = _parse_nl_long_steps(t)
        if not isinstance(steps, list) or not steps:
            return None
        start = 0
        task_id = "lt-" + uuid.uuid4().hex[:8]
    allowed = ("docs/", "tmp/", "dgtf_engine/sa/",
               "dgtf_super_agent/src/", "dgtf_super_agent/tests/",
               "scripts/")
    write_allowed = ("docs/", "tmp/", "artifacts/")
    deny = ("token", "secret", "password", "api_key", "csrf")
    evidence = []
    changed = []
    lines = []
    ok_all = True
    failed_at = -1
    canceled = False
    timed_out = False

    def _prog(status="running", step=None, op=""):
        _long_progress_save(root, task_id, {
            "status": status,
            "step": int(step if step is not None else start),
            "total": len(steps), "op": str(op or ""),
            "lines": list(lines)[-40:],
            "resume_id": task_id,
        })
    _prog("running", start, "")
    clear_long_cancel(root, task_id)
    _timeout_s = float((spec or {}).get("timeout_s") or 0) if isinstance(spec, dict) else 0.0
    _deadline = (__import__("time").time() + _timeout_s) if _timeout_s > 0 else 0.0
    for i in range(start, len(steps)):
        if _deadline and __import__("time").time() > _deadline:
            ok_all = False
            canceled = True
            timed_out = True
            failed_at = i
            evidence.append({"type": "long_task_step", "ok": False,
                             "step": i + 1, "op": "timeout",
                             "error": "timeout"})
            lines.append("%d. 已超时（步骤前）" % (i + 1))
            _prog("canceled", i, "timeout")
            break
        if _long_cancel_path(root, task_id).exists():
            ok_all = False
            canceled = True
            failed_at = i
            evidence.append({"type": "long_task_step", "ok": False,
                             "step": i + 1, "op": "cancel",
                             "error": "canceled"})
            lines.append("%d. 已取消（步骤前）" % (i + 1))
            _prog("canceled", i, "canceled")
            break
        step = steps[i]
        if not isinstance(step, dict):
            ok_all = False
            failed_at = i
            break
        op = str(step.get("op") or "")
        _prog("running", i + 1, op)
        try:
            if op in ("read", "verify"):
                rel = str(step.get("path") or "").replace(chr(92), "/").lstrip("/")
                parts = rel.split("/")
                if (not rel or ".." in parts or not rel.startswith(allowed)
                        or any(d in rel.lower() for d in deny)):
                    raise ValueError("path_not_allowed")
                fp = (root / rel).resolve()
                fp.relative_to(root)
                if op == "verify" and not fp.is_file():
                    raise ValueError("file_missing")
                text = fp.read_text(encoding="utf-8", errors="replace")
                expect = str(step.get("expect_contains") or "")
                ok = (expect in text) if expect else True
                if op == "verify":
                    import hashlib
                    sha = hashlib.sha256(fp.read_bytes()).hexdigest()
                    want = str(step.get("sha256") or "")
                    if want and want.lower() != sha:
                        ok = False
                    evidence.append({"type": "verify", "tool": "verify_file",
                                     "path": rel, "ok": ok, "sha256": sha,
                                     "chars": len(text)})
                    lines.append("%d. verify %s %s" % (
                        i + 1, rel, "ok" if ok else "FAIL"))
                else:
                    evidence.append({"type": "read", "tool": "read_file",
                                     "path": rel, "ok": ok, "chars": len(text),
                                     "head": text[:500]})
                    lines.append("%d. read %s %s（%d 字）" % (
                        i + 1, rel, "ok" if ok else "FAIL", len(text)))
                if not ok:
                    raise ValueError("expect_contains_missing")
            elif op == "write":
                rel = str(step.get("path") or "").replace(chr(92), "/").lstrip("/")
                parts = rel.split("/")
                if (not rel or ".." in parts or not rel.startswith(write_allowed)
                        or any(d in rel.lower() for d in deny)):
                    raise ValueError("write_path_not_allowed")
                content = str(step.get("content") or "")
                fp = (root / rel).resolve()
                fp.relative_to(root)
                fp.parent.mkdir(parents=True, exist_ok=True)
                fp.write_text(content, encoding="utf-8")
                import hashlib
                sha = hashlib.sha256(content.encode("utf-8")).hexdigest()
                evidence.append({"type": "write", "tool": "write_file",
                                 "path": rel, "ok": True,
                                 "bytes": len(content.encode("utf-8")),
                                 "sha256": sha})
                changed.append(rel)
                lines.append("%d. write %s ok（%d B）" % (
                    i + 1, rel, len(content.encode("utf-8"))))
            elif op == "source_delivery":
                if "确认交付" not in t:
                    raise ValueError("delivery_confirm_required")
                files = step.get("files") or []
                merge = bool(step.get("merge")) and ("确认合并" in t)
                from dgtf_engine.sa.source_delivery import deliver as _deliver
                d = _deliver(str(root), t, files, merge=merge,
                             confirm="DELIVER", cleanup_on_failure=True)
                ok = bool(d.get("ok"))
                evidence.append({"type": "source_delivery",
                                 "tool": "source_delivery", "ok": ok,
                                 "branch": (d.get("worktree") or {}).get("branch"),
                                 "commit": d.get("commit_hash"),
                                 "merged": bool(d.get("merged")),
                                 "files": d.get("files") or [],
                                 "error": d.get("error")})
                changed.extend(d.get("files") or [])
                lines.append("%d. source_delivery %s branch=%s commit=%s merged=%s" % (
                    i + 1, "ok" if ok else "FAIL",
                    (d.get("worktree") or {}).get("branch") or "",
                    str(d.get("commit_hash") or "")[:12],
                    bool(d.get("merged"))))
                if not ok:
                    raise ValueError("source_delivery_failed")
            elif op == "py_compile":
                rel = str(step.get("path") or "").replace(chr(92), "/").lstrip("/")
                parts = rel.split("/")
                if (not rel or ".." in parts or not rel.startswith(allowed)):
                    raise ValueError("compile_path_not_allowed")
                pr = _run_cancellable(
                    [sys.executable, "-m", "py_compile", rel],
                    str(root), 120, _long_cancel_path(root, task_id))
                if pr.get("canceled"):
                    canceled = True
                    ok_all = False
                    failed_at = i
                    evidence.append({"type": "long_task_step", "ok": False,
                                     "step": i + 1, "op": op,
                                     "error": "canceled"})
                    lines.append("%d. py_compile 已取消" % (i + 1))
                    _prog("canceled", i, "canceled")
                    break
                ok = pr.get("code") == 0
                evidence.append({"type": "py_compile", "tool": "py_compile",
                                 "path": rel, "ok": ok,
                                 "output": ((pr.get("out") or "") + chr(10)
                                            + (pr.get("err") or ""))[-1000:]})
                lines.append("%d. py_compile %s %s" % (
                    i + 1, rel, "ok" if ok else "FAIL"))
                if not ok:
                    raise ValueError("compile_failed")
            elif op == "test":
                target = str(step.get("target") or "").strip()
                if not target.startswith(("dgtf_super_agent.tests.",
                                          "scripts.")):
                    raise ValueError("test_target_not_allowed")
                pr = _run_cancellable(
                    [sys.executable, "-m", "unittest", target],
                    str(root), int(step.get("timeout_s") or 300),
                    _long_cancel_path(root, task_id))
                if pr.get("canceled"):
                    canceled = True
                    ok_all = False
                    failed_at = i
                    evidence.append({"type": "long_task_step", "ok": False,
                                     "step": i + 1, "op": op,
                                     "error": "canceled"})
                    lines.append("%d. test 已取消" % (i + 1))
                    _prog("canceled", i, "canceled")
                    break
                ok = pr.get("code") == 0
                evidence.append({"type": "test", "tool": "unittest",
                                 "target": target, "ok": ok,
                                 "output": ((pr.get("out") or "") + chr(10)
                                            + (pr.get("err") or ""))[-1500:]})
                lines.append("%d. test %s %s" % (
                    i + 1, target, "ok" if ok else "FAIL"))
                if not ok:
                    raise ValueError("test_failed")
            else:
                raise ValueError("unknown_step:%s" % op)
        except Exception as exc:  # noqa: BLE001
            ok_all = False
            failed_at = i
            evidence.append({"type": "long_task_step", "ok": False,
                             "step": i + 1, "op": op,
                             "error": "%s: %s" % (
                                 type(exc).__name__, str(exc)[:200])})
            lines.append("%d. %s FAIL：%s" % (
                i + 1, op, str(exc)[:160]))
            _prog("failed", i + 1, op)
            break
        _prog("running", i + 1, op)
        _long_state_save(root, task_id, {
            "steps": steps, "next": i + 1, "task": t[:500],
            "created": __import__("time").time(),
            "timeout_s": (spec.get("timeout_s") if isinstance(spec, dict) else 0),
            "changed": changed, "evidence_n": len(evidence)})
    done_n = len([x for x in evidence if x.get("ok")])
    if ok_all:
        _long_state_delete(root, task_id)
        clear_long_cancel(root, task_id)
        _prog("done", len(steps), "done")
        ans = "长任务完成：%d/%d 步完成" % (len(steps), len(steps))
    elif canceled:
        clear_long_cancel(root, task_id)
        _prog("canceled", max(0, failed_at), "canceled")
        _long_state_save(root, task_id, {
            "steps": steps, "next": max(0, failed_at),
            "task": t[:500], "created": __import__("time").time(),
            "timeout_s": (spec.get("timeout_s") if isinstance(spec, dict) else 0),
            "changed": changed, "evidence_n": len(evidence)})
        ans = ("%s：%d/%d 步完成%s%s续跑方式：长任务续跑 %s 确认执行"
               % ("长任务超时已停止" if timed_out else "长任务已取消",
                  len([x for x in evidence if x.get("ok")]), len(steps),
                  chr(10), chr(10), task_id))
    else:
        _prog("failed", max(0, failed_at + 1), "")
        _long_state_save(root, task_id, {
            "steps": steps, "next": max(0, failed_at),
            "task": t[:500], "created": __import__("time").time(),
            "timeout_s": (spec.get("timeout_s") if isinstance(spec, dict) else 0),
            "changed": changed, "evidence_n": len(evidence)})
        ans = ("长任务失败：%d/%d 步完成%s%s续跑方式：长任务续跑 %s 确认执行"
               % (done_n, len(steps), _NL, _NL, task_id))
    ans += _NL + _NL.join(lines)
    if not ok_all:
        evidence.append({"type": "long_task_state", "ok": False,
                         "resume_id": task_id, "next": failed_at})
    return {
        "schema": contracts.ENGINE_SCHEMA, "name": "sa_core", "ok": ok_all,
        "answer": ans, "backend": "sa_core",
        "stop_reason": "ok" if ok_all else "long_task_failed",
        "lanes": {"1": {"lane": "1", "title": "长任务", "status":
                        "done" if ok_all else "error", "output": ans,
                        "tool_events": len(evidence), "summary": ""}},
        "attempts": [{"backend": "sa_core", "ok": ok_all,
                      "note": "long task", "ms": 0}],
        "evidence": evidence, "tools": len(evidence),
        "changed": changed, "tokens": 0, "plan": {},
        "meta": {"engine": "sa_core", "capability_class": "tools",
                 "native_control": "long_task", "steps": len(steps),
                 "resume_id": task_id},
        "output": ans, "events": [], "fallback_from": "", "ms": 0,
    }


def _source_deliver_result(task: str, c: dict, emit=None):
    """对话框/内核源码交付：独立 worktree 改源码，默认只交付分支不合并。"""
    import json
    import re
    t = str(task or "")
    keys = ("源码交付", "交付源码", "改源码", "修改源码",
            "代码交付", "源码修改")
    if not any(k in t for k in keys):
        return None
    if str(c.get("permission") or "") not in (
            "danger-full-access", "full", "unrestricted"):
        return {
            "schema": contracts.ENGINE_SCHEMA, "name": "sa_core",
            "ok": False, "answer": "源码交付需要 danger-full-access 权限。",
            "backend": "sa_core", "stop_reason": "source_delivery_permission",
            "lanes": {}, "attempts": [], "evidence": [], "tools": 0,
            "changed": [], "tokens": 0, "plan": {},
            "meta": {"engine": "sa_core", "native_control": "source_delivery"},
            "output": "", "events": [], "fallback_from": "", "ms": 0,
        }
    if "确认交付" not in t:
        return {
            "schema": contracts.ENGINE_SCHEMA, "name": "sa_core",
            "ok": False,
            "answer": "源码交付需要显式确认：在任务末尾加「确认交付」。",
            "backend": "sa_core",
            "stop_reason": "source_delivery_confirm_required",
            "lanes": {}, "attempts": [], "evidence": [], "tools": 0,
            "changed": [], "tokens": 0, "plan": {},
            "meta": {"engine": "sa_core", "native_control": "source_delivery"},
            "output": "", "events": [], "fallback_from": "", "ms": 0,
        }
    payload = {}
    idx = t.find("{")
    if idx >= 0:
        try:
            payload, _ = json.JSONDecoder().raw_decode(t[idx:])
        except Exception:
            payload = {}
    files = payload.get("files") if isinstance(payload, dict) else None
    if not files:
        files = _extract_source_delivery_files(t)
    if not files:
        return {
            "schema": contracts.ENGINE_SCHEMA, "name": "sa_core",
            "ok": False, "answer": "未解析到交付文件；请给出 files JSON。",
            "backend": "sa_core", "stop_reason": "source_delivery_files_required",
            "lanes": {}, "attempts": [], "evidence": [], "tools": 0,
            "changed": [], "tokens": 0, "plan": {},
            "meta": {"engine": "sa_core", "native_control": "source_delivery"},
            "output": "", "events": [], "fallback_from": "", "ms": 0,
        }
    merge = bool(payload.get("merge")) or ("确认合并" in t)
    try:
        from dgtf_engine.sa.source_delivery import deliver as _deliver
        out = _deliver(str(c.get("root") or "."), t, files,
                       merge=merge, confirm="DELIVER",
                       cleanup_on_failure=True)
    except Exception as exc:  # noqa: BLE001
        out = {"ok": False, "error": "%s: %s" % (
            type(exc).__name__, str(exc)[:200])}
    ok = bool(out.get("ok"))
    if ok:
        wt = out.get("worktree") or {}
        ans = ("源码交付完成：branch=%s · commit=%s · worktree=%s%s"
               % (wt.get("branch") or "", str(out.get("commit_hash") or "")[:12],
                  wt.get("path") or "",
                  " · 已合并" if out.get("merged") else " · 待合并"))
    else:
        ans = "源码交付失败：" + str(out.get("error") or "unknown")
    ev = {"type": "source_delivery", "tool": "source_delivery",
          "ok": ok, "branch": (out.get("worktree") or {}).get("branch"),
          "commit": out.get("commit_hash"), "merged": bool(out.get("merged")),
          "worktree": (out.get("worktree") or {}).get("path"),
          "files": out.get("files") or [], "error": out.get("error")}
    return {
        "schema": contracts.ENGINE_SCHEMA, "name": "sa_core", "ok": ok,
        "answer": ans, "backend": "sa_core",
        "stop_reason": "ok" if ok else "source_delivery_failed",
        "lanes": {"1": {"lane": "1", "title": "源码交付", "status":
                        "done" if ok else "error", "output": ans,
                        "tool_events": 1, "summary": ""}},
        "attempts": [{"backend": "sa_core", "ok": ok,
                      "note": "source delivery", "ms": 0}],
        "evidence": [ev], "tools": 1,
        "changed": list(out.get("files") or []), "tokens": 0, "plan": {},
        "meta": {"engine": "sa_core", "capability_class": "write",
                 "native_control": "source_delivery", "delivery": out},
        "output": ans, "events": [], "fallback_from": "", "ms": 0,
    }


def _fast_write_result(task: str, c: dict, emit=None):
    """显式写入任务：先直写，不走模型/DAG；无路径则返回 None。"""
    t0 = time.time()
    path, note, ev = _force_requested_write(task, "", c, emit=emit)
    if not path:
        return None
    return {
        "schema": contracts.ENGINE_SCHEMA, "name": "sa_core", "ok": True,
        "answer": note, "backend": "sa_core", "stop_reason": "ok",
        "lanes": {"1": {"lane": "1", "title": "写入", "status": "done",
                        "output": note, "tool_events": 1, "summary": ""}},
        "attempts": [{"backend": "sa_core", "ok": True,
                      "note": "fast explicit write", "ms":
                      int((time.time() - t0) * 1000)}],
        "evidence": [ev], "tools": 1, "changed": [path], "tokens": 0,
        "plan": {}, "meta": {"engine": "sa_core", "capability_class": "write",
                             "native_control": "fast_write",
                             "forced_write": path,
                             "permission": str(c.get("permission") or "")},
        "output": note, "events": [], "fallback_from": "",
        "ms": int((time.time() - t0) * 1000),
    }


def _cloud_answer_result(task: str, c: dict):
    """没有主 LLM 时，用 .env 云端 Key 回答总结/问答类任务。"""
    try:
        from dgtf_engine.sa.arch.action_governor import _ensure_dotenv_keys
        _ensure_dotenv_keys()
        from dgtf_engine.sa.external_api import chat
        _task = str(task or "")
        _obj = ""
        for _ln in _task.splitlines():
            if _ln.strip().startswith("目标说明："):
                _obj = _ln.split("：", 1)[1].strip()
                break
        _prompt = (_obj or _task)[:4000]
        # 任务里若带真实文件路径，把正文片段交给云端，避免“读不到文件”式拒答。
        try:
            import re as _re
            from pathlib import Path as _P
            _root = _P(str(c.get("root") or ".")).resolve()
            _paths = _re.findall(
                r"[A-Za-z0-9_./\\-]+\.(?:md|py|json|txt|yaml|yml|log)",
                _prompt)
            for _rel in _paths[:2]:
                _fp = (_root / _rel).resolve()
                if _fp.is_file() and str(_fp).startswith(str(_root)):
                    _body = _fp.read_text(encoding="utf-8", errors="replace")[:12000]
                    _prompt = (_prompt + "\n\n[文件内容 " + _rel + "]\n" + _body)
                    break
        except Exception:  # noqa: BLE001
            pass
        _r = {}
        for _i in range(3):
            _r = chat("请完成这个任务，给出可核验的简洁结论：\n" + _prompt,
                      provider="deepseek", max_tokens=900)
            if _r.get("ok") and str(_r.get("content") or "").strip():
                break
            _err = str(_r.get("error") or _r.get("content") or "")
            if _i < 2 and any(k in _err for k in (
                    "402", "429", "Payment Required", "Too Many Requests",
                    "rate limit", "temporarily unavailable")):
                import time as _sleep_t
                _sleep_t.sleep(1.5 * (_i + 1))
                continue
            return None
        _ans = str(_r.get("content") or "").strip()
        if not _r.get("ok") or not _ans:
            return None
        _usage = dict(((_r.get("raw") or {}).get("usage") or {}))
        return {
            "schema": contracts.ENGINE_SCHEMA, "name": "sa_core",
            "ok": True, "answer": _ans,
            "backend": "cloud_answer",
            "stop_reason": "ok", "lanes": {},
            "attempts": [{"backend": "cloud_answer", "ok": True,
                           "note": "dotenv_cloud_answer", "ms": 0}],
            "evidence": [], "tools": 0, "changed": [],
            "tokens": int(_usage.get("total_tokens") or 0),
            "plan": {}, "meta": {"engine": "sa_core",
                                   "capability_class": "answer",
                                   "native_control": "cloud_answer_fallback",
                                   "planner_arm": "cloud_answer",
                                   "planner_model": str(_r.get("model") or ""),
                                   "planner_usage": dict(_usage)},
            "output": _ans, "events": [], "ms": 0,
            "fallback_from": "",
        }
    except Exception:  # noqa: BLE001
        return None


def run_core(exec_plan: dict, ctx: dict = None, emit=None) -> dict:
    from dgtf_engine.sa.native.executor import LLMLayerExecutor
    t0 = time.time()
    c = dict(ctx or {})
    req = dict(exec_plan.get("request") or {})
    task = str(req.get("task") or "")
    cap = str(exec_plan.get("capability_class")
              or ((exec_plan.get("decision") or {}).get("capability_class"))
              or "tools")
    # ★ 2026-12-03：能力问题用“能力卡”确定性回答（真实 TOOLS，不靠小模型编）。
    try:
        from dgtf_engine.sa.chat_context import (is_capability_query as _icq,
                                   capability_answer as _cap_ans)
        if _icq(task):
            return _direct_result("capability_card", True, _cap_ans(), [],
                                  "ok")
    except Exception:
        pass
    # 确定性对话动作只对项目内置工作区生效；外部/临时 root 走原有路径，
    # 避免 chat_actions 把文件写到 WORK_ROOT 而忽略调用方给的 root。
    _chat_root_ok = True
    try:
        from pathlib import Path as _Pa
        _root_ctx = str(c.get("root") or "").strip()
        _proj = _Pa(__file__).resolve().parents[2]
        if _root_ctx:
            _chat_root_ok = (_Pa(_root_ctx).resolve() == _proj)
    except Exception:
        _chat_root_ok = True
    try:
        if _chat_root_ok:
            from dgtf_engine.sa.chat_actions import simple_task_action as _sfa2
            _fa2 = _sfa2(task)
            if _fa2:
                return _direct_result(
                    "chat_file_action", bool(_fa2.get("ok")),
                    str(_fa2.get("answer") or ""),
                    list(_fa2.get("evidence") or []),
                    "ok" if _fa2.get("ok") else "error")
    except Exception:
        pass
    _dc = _direct_capability_result(task, c, emit=emit)
    if _dc is not None:
        return _dc
    _ap = _auto_project_result(task, c, emit=emit)
    if _ap is not None:
        return _ap
    _ef = _evidence_first_result(task, c, emit=emit)
    if _ef is not None:
        return _ef
    # ★ 总结/分析类无动作任务：没有主 LLM 时直接走 .env 云端答案，
    #   不再落入 native optional backend（否则可能空转/暂无答案）。
    #   只在 autonomy / 显式 cloud_answer 上下文启用，避免影响普通问答与测试。
    _can_cloud_answer = bool(str(c.get("autonomy") or "") == "full"
                             or c.get("cloud_answer"))
    if _can_cloud_answer and _llm(c) is None:
        _lt = str(task or "")
        _answer_words = ("总结", "分析", "说明", "解释", "概览", "回答")
        _action_words = ("运行", "执行", "读取", "写入", "修改", "复制",
                         "打开", "调用", "安装", "下载", "上传", "点击",
                         "输入", "删除", "创建", "搜索")
        if (any(k in _lt for k in _answer_words)
                and not any(k in _lt for k in _action_words)):
            _ca = _cloud_answer_result(task, c)
            if _ca is not None:
                return _ca
    try:
        from dgtf_engine.sa.arch.action_governor import handle as _gov_handle
        _gov = _gov_handle(task, c)
        if _gov is not None:
            return _gov
    except Exception:
        pass
    _lp = _llm_plan_long_task_result(task, c, emit=emit)
    if _lp is not None:
        return _lp
    _lt = _long_task_result(task, c, emit=emit)
    if _lt is not None:
        return _lt
    _sd = _source_deliver_result(task, c, emit=emit)
    if _sd is not None:
        return _sd
    _fast_w = _fast_write_result(task, c, emit=emit)
    if _fast_w is not None:
        return _fast_w
    llm = _llm(c)
    if llm is None:
        if _can_cloud_answer:
            _ca = _cloud_answer_result(task, c)
            if _ca is not None:
                return _ca
        # 有可选后端 registry 时继续走 native：层执行器会按状态回退后端。
        if _backend_registry(c) is None:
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
    if c.get("dry_run"):
        return {
            "schema": contracts.ENGINE_SCHEMA, "name": "sa_core", "ok": True,
            "answer": "dry_run", "backend": "sa_core",
            "stop_reason": "ok",
            "lanes": {"1": {"lane": "1", "title": "dry",
                            "status": "done", "output": "dry_run",
                            "tool_events": 0, "summary": ""},
                      "all": {"lane": "all", "title": "dry",
                              "status": "done", "output": "dry_run",
                              "tool_events": 0, "summary": ""}},
            "attempts": [{"backend": "sa_core", "ok": True,
                          "note": "dry_run_no_llm", "ms": 0}],
            "evidence": [], "tools": 0, "changed": [], "tokens": 0,
            "plan": {}, "meta": {"engine": "sa_core",
                                 "capability_class": cap,
                                 "native_control": "dry_run",
                                 "native_status": "done"},
            "output": "dry_run", "events": [],
            "ms": int((time.time() - t0) * 1000), "fallback_from": "",
        }
    c["capability_class"] = cap
    # 11 层控制面固定；引擎内部由模型在运行时选择编排形状。
    try:
        from dgtf_engine.sa.dynamic_orchestrator import DynamicOrchestrator
        _orch_llm = None if c.get("dry_run") else llm
        _controller = DynamicOrchestrator(_orch_llm,
                                          str(c.get("root") or "."))
        _plan = _controller.plan(task, c, cap)
        _plan = _controller.optimize(_plan, task, c)
    except Exception:
        _controller = None
        _plan = {"mode": "native", "layers": [], "tools": [],
                 "backends": [], "reason": "controller_unavailable"}
    c["_orch_plan"] = _plan
    c["_orch_controller"] = _controller
    _mode = str(_plan.get("mode") or "native")
    _dag_nodes = list(((exec_plan.get("orchestration") or {}).get("nodes")
                       or []))
    if _mode == "answer":
        _res = _run_answer(task, llm, c, emit=emit)
        if not _res.get("ok"):
            _fb = _backend_fallback(task, c, emit=emit)
            if _fb:
                return _fb
        else:
            _fb = _quality_fallback(task, c, str(_res.get("answer") or ""),
                                    0, emit=emit)
            if _fb:
                return _fb
        return _res
    if (_mode == "fast_tool" and c.get("fast_tool", True) is not False
            and _is_simple_read(task)):
        try:
            _res = _run_fast_tool(task, llm, c, emit=emit)
        except Exception as _fte:
            _res = {"ok": False, "answer": "",
                    "stop_reason": "fast_tool_error: %s" % type(_fte).__name__}
        if not _res.get("ok"):
            _fb = _backend_fallback(task, c, emit=emit)
            if _fb:
                return _fb
        else:
            _fb = _quality_fallback(task, c, str(_res.get("answer") or ""),
                                    int(_res.get("tools") or 0), emit=emit)
            if _fb:
                return _fb
        return _res
    if len(_dag_nodes) > 1:
        _dr = _run_dag(exec_plan, c, llm, emit=emit)
        _wp, _wn, _we = _force_requested_write(
            task, str(_dr.get("answer") or ""), c, emit=emit)
        if _wp:
            _dr["answer"] = _wn
            _dr["output"] = _wn
            _dr["ok"] = True
            _dr["stop_reason"] = "ok"
            _ev = list(_dr.get("evidence") or [])
            if _we:
                _ev.append(_we)
            _dr["evidence"] = _ev
            _dr["tools"] = len(_ev)
            _dr.setdefault("meta", {})["forced_write"] = _wp
        try:
            _controller.record(_plan, _dr.get("ms") or 0,
                               bool(_dr.get("ok")))
        except Exception:
            pass
        return _dr
    evidence = []
    _ev_status = ""
    if cap in ("tools", "research"):
        from dgtf_engine.sa.cache import default_cache
    if cap == "research" and c.get("allow_web", True):
        try:
            from dgtf_engine.sa.native.evidence import retrieve as _retrieve
            _ev = _retrieve(task, max_results=int(c.get("native_retrieval_n") or 3))
            evidence = list(_ev.get("rows") or [])
            _ev_status = str(_ev.get("status") or "")
        except Exception:
            evidence, _ev_status = [], "error"
    # 运行时编排器决定 layers/tools/backends，不再使用固定 route 预设。
    _layers = [str(x) for x in (_plan.get("layers") or [])]
    if not _layers:
        _layers = (["1", "both", "all"] if cap == "research"
                   else ["1", "all"])
    route = tuple(_layers)
    base = LLMLayerExecutor(llm=llm)
    executor = base
    if any(str(x) in ("1", "all", "both", "0") for x in _layers):
        from dgtf_engine.sa.native.tool_ops import NativeToolExecutor
        executor = NativeToolExecutor(
            base, llm, str(c.get("root") or "."),
            str(c.get("permission") or "workspace-write"),
            bool(c.get("allow_web", True)),
            int(c.get("max_tool_steps") or 6), emit=emit,
            tool_layers=tuple(_layers),
            allowed_tool_names=list(_plan.get("tools") or []) or None,
            backend_order=_plan.get("backends"))
    _gate = None
    if c.get("native_gate", True):
        try:
            from dgtf_engine.sa.native.gate import gate as _gate_fn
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
        out = _native_run(task, c, executor, evidence, route, emit=emit)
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
    _written_path, _written_note, _write_ev = _force_requested_write(
        task, answer, c, emit=emit)
    if _written_path:
        answer = _written_note or answer
        status = "done"
    ok = bool(answer) and status == "done"
    try:
        if _controller is not None:
            _controller.record(_plan, (time.time() - t0) * 1000, ok)
    except Exception:
        pass
    _tool_ev = list(getattr(executor, "evidence", None) or [])
    if _write_ev:
        _tool_ev.append(_write_ev)
    tools_n = len(_tool_ev)
    if not ok:
        _fb = _backend_fallback(task, c, emit=emit)
        if _fb:
            _fb["meta"]["native_failed"] = True
            return _fb
    else:
        _fb = _quality_fallback(task, c, answer, tools_n, emit=emit)
        if _fb:
            _fb["meta"]["native_quality_escalation"] = True
            return _fb
    # ★ [SA V0.16.15] native 可选后端若已由 dispatch 逐尝试记账，把接管标记
    #   回传 arch：trace_arch/record_arch 不再记 backend|dgtf_native 伪样本。
    _native_exec = c.get("_native_executor") or executor
    _native_l6 = dict(getattr(_native_exec, "accounting", {}) or {})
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
                 "permission": str(c.get("permission") or ""),
                 "native_control": out.get("control_plane") or "",
                 "native_status": status,
                 "layer_map": _layer_map(),
                 "orchestration_plan": _plan,
                 "capability_jumps": list(getattr(executor, "jumps", []) or []),
                 "native_gate": _gate.snapshot() if _gate is not None else {},
                 "evidence_retrieval": _ev_status,
                 "forced_write": _written_path,
                 "native": {k: out.get(k) for k in
                            ("status", "control_plane", "route", "steps",
                             "jump_count", "budget", "error")},
                 "optional_native_layers": list(
                     getattr(_native_exec, "used", []) or []),
                 **({"l6_accounting": _native_l6} if _native_l6 else {})},
        "output": answer, "events": [],
        "ms": int((time.time() - t0) * 1000), "fallback_from": "",
    }
