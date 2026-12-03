# -*- coding: utf-8 -*-
"""混合系统打法：统一选路、回退顺序与停止规则。

四条臂：
- deterministic：fast_plan / 模板 / 脚本，先走确定性。
- engine：DGTF 11 层 / DNT 证据门 / verifier，负责可信执行与验收。
- local：llama 8080 / Forge 8081 本地规划与推理。
- cloud：外部 API / DSH，作为本地不可用或质量不足时的后手。

原则：确定性优先、证据先行、本地优先、云为后手、每轮可停。
"""
from __future__ import annotations

import hashlib
import re

ARMS = {
    "deterministic": "fast_plan / 模板 / 脚本",
    "engine": "DGTF 11层 / DNT / verifier",
    "local": "llama8080 / Forge8081 本地规划",
    "cloud": "外部 API / DSH 后手",
    "mcp": "MCP 工具（桌面/应用/互联网）",
}

_DETERMINISTIC = re.compile(
    r"(运行命令|执行命令|创建文件|读取文件|删除文件|修复.+替换为|"
    r"打开\s*(?:https?|file)://|填写\s*[#.]|点击\s*[#.]|"
    r"(?:TOdo|TODO|FIXME).*扫描|巡检|检查\s*DSH|截屏|截图)")


def _env_bool(name: str, default: bool = True) -> bool:
    import os
    raw = str(os.getenv(name, "")).strip().lower()
    if not raw:
        return default
    return raw not in ("0", "false", "no", "off")


def cost_policy() -> str:
    import os
    raw = str(os.getenv("DGTF_HYBRID_COST_POLICY", "balanced")).strip().lower()
    return raw if raw in ("balanced", "cheap", "speed", "auto") else "balanced"


def _cloud_configured() -> bool:
    import os
    raw = str(os.getenv("DGTF_HYBRID_CLOUD_READY", "")).strip().lower()
    if raw:
        return raw not in ("0", "false", "no", "off")
    keys = ("DGTF_CLOUD_BASE_URL", "DGTF_CLOUD_API_KEY",
            "DEEPSEEK_API_KEY", "OPENAI_API_KEY", "DGTF_DSH_BASE_URL")
    return any(str(os.getenv(k, "")).strip() for k in keys)


def _enabled(ctx: dict) -> dict:
    ctx = dict(ctx or {})
    return {
        "local": bool(ctx.get("local_ready",
                           _env_bool("DGTF_HYBRID_LOCAL_READY", True))),
        "cloud": bool(ctx.get("cloud_ready", _cloud_configured())),
        "dsh": bool(ctx.get("dsh_ready",
                         _env_bool("DGTF_HYBRID_DSH_READY", True))),
        "mcp": bool(ctx.get("mcp_ready",
                          _env_bool("DGTF_HYBRID_MCP_READY", True))),
    }


def estimate(task: str, ctx: dict = None, state: dict = None) -> dict:
    """粗略估算 cloud 臂的 token/延迟成本，用于预算决策。"""
    import os
    t = str(task or "")
    chars = len(t)
    # 中文约 1.5 字/token，加系统提示与 JSON 约束固定开销。
    est_tokens = int(chars / 1.5) + 900
    _costs = dict((state or {}).get("costs") or
                  (ctx or {}).get("hybrid_costs") or {})
    try:
        avg = int(_costs.get("cloud_avg_tokens")
                  or os.getenv("DGTF_HYBRID_CLOUD_AVG_TOKENS", "1021") or 1021)
    except Exception:  # noqa: BLE001
        avg = 1021
    try:
        latency = int(_costs.get("cloud_avg_ms")
                      or os.getenv("DGTF_HYBRID_CLOUD_AVG_MS", "1600") or 1600)
    except Exception:  # noqa: BLE001
        latency = 1600
    try:
        mcp_ms = int(_costs.get("mcp_avg_ms")
                     or os.getenv("DGTF_HYBRID_MCP_AVG_MS", "900") or 900)
    except Exception:  # noqa: BLE001
        mcp_ms = 900
    return {"est_tokens": max(est_tokens, avg),
            "cloud_avg_tokens": avg, "est_latency_ms": latency,
            "mcp_avg_ms": mcp_ms, "mcp_est_ms": mcp_ms,
            "chars": chars}


def plan(task: str, ctx: dict = None, state: dict = None) -> dict:
    t = str(task or "")
    ctx = dict(ctx or {})
    state = dict(state or {})
    dnt = dict(state.get("dnt") or {})
    evidence = list(state.get("evidence") or ctx.get("evidence") or [])
    en = _enabled(ctx)
    arms = []
    if (str(dnt.get("state") or "") in ("undecided", "pending")
            and not evidence):
        mode = "evidence_first"
        arms = ["engine", "mcp", "deterministic", "local", "cloud"]
    elif re.search(r"\bMCP\b|mcp_call|调用\s*MCP", t, re.I):
        mode = "mcp_first"
        arms = ["mcp", "deterministic", "engine", "local", "cloud"]
    elif _DETERMINISTIC.search(t):
        mode = "deterministic_first"
        arms = ["deterministic", "engine", "mcp", "local", "cloud"]
    elif ctx.get("open_ended") or any(k in t for k in ("研究", "分析", "规划", "方案", "设计")):
        mode = "local_first"
        arms = ["engine", "mcp", "local", "cloud", "deterministic"]
    else:
        mode = "engine_first"
        arms = ["engine", "mcp", "local", "cloud", "deterministic"]
    budget = dict(ctx.get("budget") or {})
    est = estimate(t, ctx, state)
    _policy = cost_policy()
    _resolved = _policy
    _auto_reason = ""
    if _policy == "auto":
        import os
        _max_lat = int(budget.get("max_latency_ms")
                       or os.getenv("DGTF_HYBRID_MAX_LATENCY_MS", "0") or 0)
        _max_tok = int(budget.get("max_tokens")
                       or os.getenv("DGTF_HYBRID_MAX_TOKENS", "0") or 0)
        if _max_tok and est["est_tokens"] > _max_tok:
            _resolved, _auto_reason = "cheap", "token_budget_exceeded"
        elif (re.search(r"\bMCP\b|mcp_call|调用\s*MCP", t, re.I)
              and en.get("mcp")):
            _resolved, _auto_reason = "mcp_local", "mcp_local_fast"
        elif (_max_lat and en.get("cloud")
              and est["est_latency_ms"] <= _max_lat):
            _resolved, _auto_reason = "speed", "latency_target_needs_cloud"
        else:
            _resolved, _auto_reason = "balanced", "no_target_requires_cloud"
    _want_cheap = bool(ctx.get("prefer_cheap") or _env_bool(
        "DGTF_HYBRID_PREFER_CHEAP", False) or _resolved == "cheap")
    _max_tokens = int(budget.get("max_tokens") or ctx.get("max_tokens") or 0)
    _cloud_blocked = ""
    if not en.get("cloud"):
        _cloud_blocked = "cloud_not_configured"
    elif _want_cheap:
        _cloud_blocked = "prefer_cheap"
    elif _max_tokens and (_max_tokens < 1000
                          or est["est_tokens"] > _max_tokens):
        _cloud_blocked = "token_budget_too_low"
    ordered = []
    for arm in arms:
        if arm == "cloud" and _cloud_blocked:
            continue
        if arm in ("local", "cloud", "mcp") and not en.get(arm):
            continue
        ordered.append({"arm": arm, "role": ARMS.get(arm, ""),
                        "available": True})
    if not ordered:
        ordered = [{"arm": "engine", "role": ARMS["engine"], "available": True}]
    stop = {"rule": "evidence_sufficient", "novelty_patience": 2,
            "max_rounds": 3}
    if mode == "evidence_first":
        stop["rule"] = "evidence_before_write"
    out = {"schema": "meta_dgtf.hybrid_strategy.v1", "mode": mode,
           "arms": ordered, "stop": stop,
           "cost_policy": _policy, "resolved_policy": _resolved,
           "auto_reason": _auto_reason,
           "budget": {"prefer_cheap": _want_cheap,
                      "max_tokens": _max_tokens,
                      "cloud_blocked": _cloud_blocked,
                      "estimate": est},
           "task_hash": hashlib.sha256(t.encode("utf-8", "replace")).hexdigest()[:16],
           "first_arm": ordered[0]["arm"],
           "fallback_policy": "local_first_cloud_last",
           "note": "确定性优先、证据先行、本地优先、云为后手"}
    return out


def summary(p: dict) -> str:
    p = dict(p or {})
    arms = ",".join(str(x.get("arm")) for x in (p.get("arms") or []))
    return "%s | %s | stop=%s" % (p.get("mode"), arms,
                                  (p.get("stop") or {}).get("rule"))
