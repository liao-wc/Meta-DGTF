# -*- coding: utf-8 -*-
"""Capacity registry and engine ranking for the coordination plane."""
from __future__ import annotations

from dgtf_engine.sa.arch import contracts

CAPABILITIES = {
    "backend_chain": {"fast_chat", "synthesis", "answer", "vision"},
    "agent_loop": {"read_tools", "write_tools", "execute", "code", "research"},
    "dgtf_native": {"reasoning", "research", "evidence", "closure"},
    "kernel_engine": {"deep_verify", "research", "production"},
    "dry": {"preview"},
}

COST = {"backend_chain": 3, "agent_loop": 3, "dgtf_native": 3,
        "kernel_engine": 3, "dry": 0}
QUALITY = {"backend_chain": 3, "agent_loop": 4, "dgtf_native": 4,
           "kernel_engine": 5, "dry": 0}


def engine_capabilities() -> dict:
    return {name: sorted(CAPABILITIES.get(name, set()))
            for name in contracts.ENGINE_NAMES}


def _health(name: str, ctx: dict) -> float:
    if name == "dgtf_native":
        try:
            from dgtf_engine.sa.arch.dgtf_native.gate import gate
            snap = gate().snapshot()
            if int(snap.get("rejected") or 0) > 0:
                return 0.3
            if float(snap.get("error_rate") or 0) > 0.2:
                return 0.5
        except Exception:
            pass
        try:
            from dgtf_engine.sa.arch.dgtf_native.policy import breaker_open
            if breaker_open(ctx.get("root")):
                return 0.2
        except Exception:
            pass
    return 1.0


def _score(name: str, profile: dict, ctx: dict) -> tuple:
    caps = CAPABILITIES.get(name, set())
    side = str(profile.get("side_effect") or "none")
    intent = str(profile.get("intent") or "chat")
    score = 0.0
    why = []
    if side in ("write", "execute"):
        if name != "agent_loop":
            return -100.0, ["side_effect_requires_agent_loop"]
        score += 10
        why.append("真实工具/副作用")
    elif intent == "vision":
        if name != "backend_chain":
            return -100.0, ["vision_requires_backend"]
        score += 10
        why.append("视觉后端")
    elif profile.get("pure_chat"):
        if name != "backend_chain":
            return -100.0, ["chat_fast_path"]
        score += 10
        why.append("纯对话快路径")
    elif profile.get("requires_tools"):
        if name not in ("agent_loop", "dgtf_native"):
            return -100.0, ["no_tool_capability"]
        if name == "dgtf_native" and not ctx.get("native_tools"):
            return -100.0, ["native_tools_off"]
        score += 7 if name == "agent_loop" else 4
        why.append("只读工具")
    elif intent in ("research", "decision"):
        if name == "dgtf_native":
            score += 8
            why.append("研究/推理/闭合")
        elif name == "kernel_engine":
            score += 7
            why.append("深度验证/生产")
        elif name == "agent_loop":
            score += 5
            why.append("工具研究")
        elif name == "backend_chain":
            score += 2
            why.append("快速合成")
        else:
            return -100.0, ["unsupported_research"]
    else:
        score += 2 if name == "backend_chain" else 1
    if "evidence" in caps and profile.get("evidence_need"):
        score += 1
    score += float(QUALITY.get(name, 0)) * 0.2
    score -= float(COST.get(name, 3)) * 0.1
    score *= _health(name, ctx)
    try:
        from dgtf_engine.sa.arch.coordination.feedback import adjustment
        score += adjustment(name, profile, ctx.get("root"))
    except Exception:
        pass
    return round(score, 4), why


def rank_engines(profile: dict, ctx: dict = None) -> list:
    out = []
    for name in contracts.ENGINE_NAMES:
        if name == "dry":
            continue
        score, why = _score(name, profile, dict(ctx or {}))
        if score > -50:
            out.append({"engine": name, "score": score,
                        "why": why,
                        "capabilities": sorted(CAPABILITIES.get(name, set()))})
    out.sort(key=lambda x: (-float(x["score"]), x["engine"]))
    return out


def select_engine(profile: dict, ctx: dict = None) -> dict:
    explicit = str((ctx or {}).get("engine") or "").strip()
    if explicit in contracts.ENGINE_NAMES:
        return {"engine": explicit, "score": 100.0,
                "why": ["显式引擎"], "explicit": True}
    ranked = rank_engines(profile, ctx)
    if not ranked:
        return {"engine": "backend_chain", "score": 0.0,
                "why": ["无可用能力，回退对话"], "explicit": False}
    best = ranked[0]
    best["explicit"] = False
    return best
