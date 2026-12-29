# -*- coding: utf-8 -*-
"""L4 oracle 决策层：显式、纯函数、可审计的 Decision。

只做决策，不执行、不探测网络。后端可用性由 backend_dispatch.plan() 统一
判断一次，避免“上游选中 A、下游实际跑 B”。
"""
from __future__ import annotations

import os
from pathlib import Path

from dgtf_engine.sa.arch import contracts, symbolic

_DEEP_WORDS = ("完整研究", "深度研究", "深度分析", "全面调研", "整跑引擎",
               "生产链", "四层推理", "full research", "deep research")
_EXPLAIN_PREFIX = ("介绍", "解释", "说明", "讲讲", "聊聊", "说说",
                   "什么是", "怎么理解", "如何理解", "描述一下", "介绍一下")
_TOOL_VERBS = ("修改", "新建", "创建", "删除", "写入", "写入文件", "运行命令",
               "执行命令", "安装", "部署", "交付", "修复", "测试项目",
               "检查项", "读取文件", "打开文件", "发邮件", "搜索网页")


def _is_explain_question(task: str) -> bool:
    t = str(task or "").strip()
    low = t.lower()
    if not any(low.startswith(p) for p in _EXPLAIN_PREFIX):
        return False
    if any(v in t for v in _TOOL_VERBS):
        return False
    if any(v in t for v in ("最新", "最近", "实时", "本周", "本月")):
        return False
    return True


def _remote_key(root: str) -> bool:
    for name in ("Super_Agent_API_KEY", "Super-Agent_API_KEY",
                 "DEEPSEEK_API_KEY", "DGTF_API_KEY"):
        if str(os.getenv(name) or "").strip():
            return True
    try:
        env = Path(root or contracts.default_root()) / ".env"
        if env.is_file():
            for line in env.read_text(encoding="utf-8", errors="replace").splitlines():
                s = line.strip()
                if not s or s.startswith("#") or "=" not in s:
                    continue
                k, v = s.split("=", 1)
                if k.strip() in ("Super_Agent_API_KEY", "Super-Agent_API_KEY",
                                 "DEEPSEEK_API_KEY", "DGTF_API_KEY") and v.strip():
                    return True
    except Exception:
        pass
    return False


def _budget(task: str, ctx: dict, engine: str) -> dict:
    try:
        from dgtf_engine.sa.executor_port import estimate_steps as _est
        max_steps, max_tool_steps = _est(str(task or ""), ctx)
    except Exception:
        max_steps, max_tool_steps = 4, 4
    if ctx.get("max_steps") is not None:
        max_steps = max(1, int(ctx.get("max_steps") or max_steps))
    if ctx.get("max_tool_steps") is not None:
        max_tool_steps = max(1, int(ctx.get("max_tool_steps") or max_tool_steps))
    try:
        max_wall = float(ctx.get("task_timeout_s")
                         or (300.0 if engine == "dgtf_engine" else 240.0))
    except Exception:
        max_wall = 240.0
    return {"max_steps": int(max_steps), "max_tool_steps": int(max_tool_steps),
            "max_wall_s": max(10.0, max_wall),
            "max_tokens": int(ctx.get("max_tokens") or 0)}


def decide(request: dict, registry, feedback=None) -> dict:
    """返回 Decision dict（contracts.decision_record 的形状 + plan）。"""
    from dgtf_engine.sa import backend_dispatch as bd

    task = str((request or {}).get("task") or "")
    ctx = dict((request or {}).get("ctx") or {})
    root = str((request or {}).get("root") or contracts.default_root())
    p = bd.plan(task, ctx, registry)
    chain = list(p.get("chain") or [])
    why = ["后端链：" + (" → ".join(chain) if chain else "(空)")]
    why.extend(["排序：" + str(x)[:160] for x in (p.get("reasons") or [])[:4]])

    want_tools = bd.needs_tools(task, ctx)
    write_intent = bd.write_intent(task, ctx)
    _explain = _is_explain_question(task)
    if _explain:
        want_tools = False
        write_intent = False
        why.append("解释型问题：强制对话回答")
    images = bool(ctx.get("images"))
    explicit_backend = str(ctx.get("backend") or "").strip()
    prefer = str(ctx.get("prefer_backend") or "").strip()
    explicit_engine = str(ctx.get("engine") or ctx.get("arch_engine") or "").strip()
    low = task.lower()
    # 全权限/接管模式：不设能力上限，权限提升为 workspace-write，
    # 联网/工具全开；纯对话仍走快路径，有动作/工具的任务交给
    # agent_loop 让模型自主选择工具。
    _full = (str(ctx.get("autonomy") or ctx.get("autonomy_mode") or "").lower()
             in ("full", "takeover", "unrestricted", "open")
             or str(ctx.get("permission") or "").lower()
             in ("full", "danger-full-access", "unrestricted"))
    if _full:
        ctx["permission"] = "workspace-write"
        ctx["allow_web"] = True
        ctx["allowed_tools"] = list(ctx.get("allowed_tools") or ["*"])
        ctx["write_intent"] = bool(write_intent or ctx.get("write_intent"))
        why.append("full_autonomy：权限全开，模型自选能力")

    _native_policy = str(ctx.get("native_policy")
                        or os.getenv("DGTF_SA_NATIVE_POLICY", "auto"))
    _native_policy = _native_policy.strip().lower()
    _native_eligible = (not write_intent and not images
                        and not ctx.get("dry_run")
                        and prefer != "engine"
                        and (any(w in low for w in _DEEP_WORDS)
                             or (want_tools
                                 and bool(ctx.get("native_tools"))
                                 and str((request or {}).get("permission") or "")
                                 == "read-only")))
    if _native_policy in ("takeover", "on", "true", "auto", "canary", "shadow", "observe"):
        try:
            from dgtf_engine.sa.native import policy as _native_policy_mod
            _np_ok, _np_why = _native_policy_mod.eligible(
                task, request, ctx, root)
            _native_eligible = bool(_native_eligible and _np_ok)
            if not _np_ok:
                why.append("native_policy guard：" + str(_np_why))
        except Exception as _np_exc:  # noqa: BLE001
            _native_eligible = False
            why.append("native_policy guard 异常：" + str(_np_exc)[:120])
    engine = "backend_chain"
    if explicit_engine in contracts.ENGINE_NAMES:
        engine = explicit_engine
        why.append("显式引擎：" + engine)
    elif prefer in ("kernel", "kernel_engine") or bool(ctx.get("use_kernel_engine")):
        engine = "kernel_engine"
        why.append("显式要求移植内核：kernel_engine")
    elif _full and not ctx.get("dry_run") and not images:
        _greet = (len(task.strip()) <= 12 and any(
            w in low for w in ("你好", "您好", "hi", "hello", "嗨", "在吗",
                               "谢谢", "再见", "早", "晚上好")))
        _fresh = any(w in low for w in (
            "最新", "实时", "天气", "新闻", "股价", "汇率", "本周", "本月",
            "最近发布", "刚刚"))
        if _greet or _explain:
            engine = "backend_chain"
            _class = "chat"
            why.append("full_autonomy：寒暄/解释→chat，走快速回答")
        elif want_tools or write_intent or _fresh:
            engine = "agent_loop"
            _class = "tools"
            why.append("full_autonomy：需要工具/时效→tools")
        elif any(w in low for w in _DEEP_WORDS):
            engine = "dgtf_native"
            _class = "research"
            why.append("full_autonomy：深度研究→research")
        else:
            engine = "backend_chain"
            _class = "answer"
            why.append("full_autonomy：纯回答→answer")
        # 规则没命中时，让模型自己判断是否需要工具/研究。
        if _class == "answer" and not _greet:
            try:
                from dgtf_engine.sa.arch.intent_router import classify as _classify
                _ir = _classify(task, ctx)
                _ic = str(_ir.get("capability_class") or "")
                if _ic == "tools":
                    _class = "tools"
                    want_tools = True
                    engine = "agent_loop"
                    why.append("model_intent：需要工具/改项目")
                elif _ic == "research":
                    _class = "research"
                    engine = "dgtf_native"
                    why.append("model_intent：需要研究")
            except Exception:
                pass
        ctx["capability_class"] = _class
    elif _native_policy in ("takeover", "on", "true", "auto", "canary") and _native_eligible:
        engine = "dgtf_native"
        why.append("native_policy=%s：只读/研究任务走 DGTF native" % _native_policy)
    elif _explain:
        engine = "backend_chain"
        why.append("解释型问题：对话直答")
    elif prefer == "engine" or any(w in low for w in _DEEP_WORDS):
        engine = "kernel_engine"
        why.append("深度研究/满血引擎：kernel_engine（移植 V2.4.1）")
    elif ctx.get("dry_run"):
        engine = "dry"
        why.append("演练：dry")
    elif images:
        engine = "backend_chain"
        why.append("带图：只走 vision 后端")
    elif explicit_backend:
        engine = "dgtf_engine" if explicit_backend == "engine" else "backend_chain"
        why.append("显式后端：" + explicit_backend + "（排他）")
    elif ((want_tools or write_intent) and _remote_key(root)
          and chain and chain[0] == "remote"
          and str((request or {}).get("permission") or "") != "read-only"):
        engine = "agent_loop"
        why.append("工具任务 + remote 可用：走四层 agent_loop")
    elif want_tools:
        engine = "backend_chain"
        why.append("工具任务：后端链执行")
    else:
        engine = "backend_chain"
        why.append("对话任务：后端链直答")

    explicit_route = ctx.get("route") if ctx.get("route") is not None else ctx.get("arch_route")
    if explicit_route is not None:
        route = symbolic.normalize_route(explicit_route,
                                         symbolic.ROUTE_PRESETS["chat"])
        why.append("显式路线：" + ",".join(route))
    elif engine in ("dgtf_engine", "kernel_engine", "dgtf_native"):
        route = symbolic.ROUTE_PRESETS["research"]
    elif engine == "agent_loop":
        route = symbolic.ROUTE_PRESETS["tools"]
    elif engine == "dry":
        route = symbolic.ROUTE_PRESETS["dry"]
    else:
        route = symbolic.ROUTE_PRESETS["chat"]

    if engine in ("dgtf_engine", "kernel_engine"):
        need, family = "deep", "deep"
    elif engine == "dgtf_native":
        need, family = ("deep", "deep") if any(w in low for w in _DEEP_WORDS) else ("research", "research")
    elif engine == "agent_loop" or write_intent:
        need, family = "execute", "execute"
    elif want_tools:
        need, family = "research", "research"
    elif images:
        need, family = "vision", "answer"
    elif engine == "dry":
        need, family = "preview", "meta"
    else:
        need, family = "answer", "answer"

    budget = _budget(task, ctx, engine)
    confidence = 0.9 if (explicit_engine or explicit_backend or explicit_route is not None) else (
        0.85 if engine in ("dry", "dgtf_engine") else (
            0.8 if engine == "agent_loop" else 0.72))
    if not chain:
        confidence = min(confidence, 0.3)
        why.append("没有可用后端")

    rec = contracts.decision_record(
        need=need, family=family, engine=engine, chain=chain, route=route,
        budget=budget, why=why, confidence=confidence,
        action="decide", plan={"chain": chain, "chosen": p.get("chosen") or "",
                               "reasons": list(p.get("reasons") or []),
                               "unavailable": list(p.get("unavailable") or []),
                               # ★ [SA V0.16.12] 把 plan 的意图/任务类带给
                               #   dispatch：否则 planned 链执行时只能退回全类
                               #   熔断/负缓存，展示的链与实际执行可能相反。
                               "task_class": str(p.get("task_class") or ""),
                               "intents": list(p.get("intents") or [])})
    if _native_policy == "shadow" and _native_eligible:
        rec["native_shadow"] = {
            "eligible": True,
            "would_engine": "dgtf_native",
            "would_route": list(symbolic.ROUTE_PRESETS["research"]),
            "actual_engine": engine,
            "active": False}
        rec["why"].append("native_policy=shadow：记录不含执行的 native 候选")
    rec["write_intent"] = bool(write_intent)
    rec["needs_tools"] = bool(want_tools)
    if "capability_class" not in ctx:
        if images:
            ctx["capability_class"] = "vision"
        elif ctx.get("dry_run"):
            ctx["capability_class"] = "preview"
        elif want_tools or write_intent:
            ctx["capability_class"] = "tools"
        elif any(w in low for w in _DEEP_WORDS):
            ctx["capability_class"] = "research"
        else:
            ctx["capability_class"] = "answer"
    rec["capability_class"] = str(ctx.get("capability_class") or "answer")
    if str(ctx.get("autonomy") or "") == "full":
        try:
            from dgtf_engine.sa.arch.intent_router import classify as _classify_final
            rec["intent_router"] = _classify_final(task, ctx)
        except Exception:
            rec["intent_router"] = {}
    else:
        rec["intent_router"] = {}
    if _full:
        rec["autonomy"] = "full"
        rec["full_access"] = True
    rec["feedback"] = dict(feedback or {})
    # L4 在深度引擎路径上直接调用移植后的 dgtf_v2 oracle（route family）。
    if engine in ("dgtf_engine", "kernel_engine"):
        try:
            from dgtf_engine.sa.arch import kernel as _kernel
            kr = _kernel.oracle_route(task)
            rec["kernel_route"] = {
                "schema": str(kr.get("schema") or ""),
                "route": str(kr.get("route") or ""),
                "family": str(kr.get("family") or ""),
                "confidence": float(kr.get("confidence") or 0),
                "action": str(kr.get("action") or ""),
                "need": str(((kr.get("subgoal") or {}).get("need")) or ""),
            }
            rec["why"].append("kernel route=" + rec["kernel_route"]["route"])
        except Exception as exc:  # noqa: BLE001
            rec["kernel_error"] = "%s: %s" % (type(exc).__name__,
                                              str(exc)[:160])
    return rec


def _log_path(root: str) -> Path:
    return Path(root or contracts.default_root()) / "dgtf_memory" / "super_agent_arch" / "decisions.jsonl"


def record(root: str, decision: dict, outcome: dict) -> bool:
    """有界决策日志；只记事实，不记 prompt/密钥。失败不抛。"""
    import json
    import time
    try:
        p = _log_path(root)
        p.parent.mkdir(parents=True, exist_ok=True)
        row = {
            "ts": round(time.time(), 1),
            "run_id": str((outcome or {}).get("run_id") or ""),
            "need": str((decision or {}).get("need") or ""),
            "family": str((decision or {}).get("family") or ""),
            "engine": str((decision or {}).get("engine") or ""),
            "chain": list((decision or {}).get("chain") or []),
            "route": list((decision or {}).get("route") or []),
            "status": str((outcome or {}).get("status") or ""),
            "stop_reason": str((outcome or {}).get("stop_reason") or ""),
            "ok": bool((outcome or {}).get("ok")),
            "confidence": float((decision or {}).get("confidence") or 0),
        }
        with p.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(row, ensure_ascii=False) + chr(10))
        try:
            lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
            if len(lines) > 500:
                p.write_text(chr(10).join(lines[-500:]) + chr(10),
                             encoding="utf-8")
        except Exception:
            pass
        return True
    except Exception:
        return False
