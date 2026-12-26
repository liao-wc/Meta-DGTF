# -*- coding: utf-8 -*-
"""本地 35B 端点的提示词上下文预算（唯一实现）。

实测（2026-12-26，qwen3.6-35b-a3b，n_ctx=16384）：中文提示词约
3 tokens/字；外部验证 guardian 的 q/ans/summary 拼接曾达 17037 tokens
⇒ HTTP 400 exceeds context size，AI 双评也逼近 15794 tokens。
本模块把「上下文预算 + 裁剪优先级」收成一处，供 external_pipeline 与
answer_at_stop 共用；云端端点不受影响。
"""
from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
DEFAULT_CTX_TOKENS = 16384
TOKENS_PER_CHAR = 3             # 中文上界（实测 2.9~3.1 tokens/字）
DEFAULT_RESERVE_TOKENS = 2048   # chat template + max_tokens + 安全余量
MIN_CHARS = 400


_CFG_CTX_CACHE = {"mtime": None, "val": None}


def _config_ctx():
    """读 dgtf_config.yaml 的 api.local_ctx_tokens（与 start_wackmall.py --ctx 对齐）。"""
    try:
        import yaml
        p = ROOT / "dgtf_config.yaml"
        mt = p.stat().st_mtime
        if _CFG_CTX_CACHE["mtime"] != mt:
            cfg = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
            _CFG_CTX_CACHE["val"] = (cfg.get("api") or {}).get("local_ctx_tokens")
            _CFG_CTX_CACHE["mtime"] = mt
        return _CFG_CTX_CACHE["val"]
    except Exception:  # noqa: BLE001
        return None


def ctx_tokens(env=None) -> int:
    """本地端点上下文窗口：env DGTF_EXTERNAL_AI_CTX > config api.local_ctx_tokens > 16384。"""
    raw = (env if env is not None else os.environ).get("DGTF_EXTERNAL_AI_CTX")
    if not raw:
        raw = _config_ctx()
    try:
        n = int(str(raw or DEFAULT_CTX_TOKENS))
    except (TypeError, ValueError):
        n = DEFAULT_CTX_TOKENS
    return max(1024, n)


def char_budget(ctx=None, reserve=DEFAULT_RESERVE_TOKENS,
                tokens_per_char=TOKENS_PER_CHAR, env=None) -> int:
    """按最坏中文 token 密度换算提示词正文字符上限，给输出与模板留余量。"""
    c = ctx if ctx is not None else ctx_tokens(env)
    r = max(0, int(reserve or 0))
    t = max(1, int(tokens_per_char or TOKENS_PER_CHAR))
    return max(MIN_CHARS, (int(c) - r) // t)


def fit(q, ans, summary="", fmt="", caps=None, order=None, ctx=None, env=None,
        overhead=0):
    """按预算裁剪 q/ans/summary；固定格式说明 fmt 与 overhead 不参与裁剪。

    caps: 各段的第一刀上限（与旧行为对齐）；order: 裁剪优先级（先裁信息价值最低段）。
    overhead: 模板里的固定标签字符数（如「【问题】」「【答案摘要】」）。
    返回 dict，含裁剪后各段、budget、truncated 与实际总字符数 chars。
    """
    caps = caps or {}
    order = order or ("summary", "ans", "q")
    overhead = max(0, int(overhead or 0))
    parts = {
        "q": str(q or "")[:int(caps.get("q", 1500))],
        "ans": str(ans or "")[:int(caps.get("ans", 5000))],
        "summary": str(summary or "")[:int(caps.get("summary", 4000))],
    }
    fmt = str(fmt or "")
    budget = char_budget(ctx=ctx, env=env)
    total = lambda: sum(len(v) for v in parts.values()) + len(fmt) + overhead
    before = total()
    for key in order:
        over = total() - budget
        if over <= 0:
            break
        if key not in parts:
            continue
        floor = min(200, len(parts[key]))
        parts[key] = parts[key][:max(floor, len(parts[key]) - over)]
    # 各段都到地板后仍超预算：按 summary → ans → q 硬截到预算内
    over = total() - budget
    if over > 0:
        for key in ("summary", "ans", "q"):
            take = min(over, len(parts[key]))
            parts[key] = parts[key][:len(parts[key]) - take]
            over -= take
            if over <= 0:
                break
    return {"q": parts["q"], "ans": parts["ans"], "summary": parts["summary"],
            "fmt": fmt, "overhead": overhead, "budget": budget,
            "truncated": before > budget, "chars": total()}


def estimate_tokens(text) -> int:
    """按最坏中文密度估算 tokens（不含 chat template）。"""
    return len(str(text or "")) * TOKENS_PER_CHAR


def observe(owner, prompt_text, max_tokens=0, ctx=None) -> dict:
    """记录一次本地调用是否超上下文窗口（只观测，不改请求）。

    ★ [V2.4.24] V2.4.19 真跑首轮（--ctx 8192）主链 8.7k~9.4k tokens 请求
      全部 400，产物却查不到「超窗口」这件事。这里在 owner 上累计
      prompt_budget_stats：ctx / calls / over_calls / max_est_tokens，
      引擎 _pack_result 写入产物 llm_prompt_budget，便于直接定位
      是 --ctx / api.local_ctx_tokens 配小，而不是盲猜 400。
    """
    try:
        c = int(ctx) if ctx is not None else ctx_tokens()
    except Exception:  # noqa: BLE001
        c = DEFAULT_CTX_TOKENS
    est = estimate_tokens(prompt_text) + max(0, int(max_tokens or 0))
    st = getattr(owner, "prompt_budget_stats", None)
    if not isinstance(st, dict):
        st = {"ctx": c, "calls": 0, "over_calls": 0, "max_est_tokens": 0}
    st["ctx"] = c
    st["calls"] = int(st.get("calls") or 0) + 1
    over = est > c
    if over:
        st["over_calls"] = int(st.get("over_calls") or 0) + 1
    st["max_est_tokens"] = max(int(st.get("max_est_tokens") or 0), est)
    owner.prompt_budget_stats = st
    return {**st, "est_tokens": est, "over": over}


def record_actual(owner, prompt_tokens, completion_tokens=0) -> dict:
    """记录一次成功调用的实测 usage 峰值（与估算对照，可校准 3 tokens/字）。

    ★ [V2.4.25] 估算只用于发送前预判；真实是否逼近窗口要看 API 返回的
      prompt_tokens / completion_tokens。累计 actual_calls、
      max_actual_prompt_tokens、max_actual_total_tokens；全 0 不记。
    """
    pt = _int(prompt_tokens)
    ct = _int(completion_tokens)
    if pt <= 0 and ct <= 0:
        return {}
    st = getattr(owner, "prompt_budget_stats", None)
    if not isinstance(st, dict):
        try:
            c = ctx_tokens()
        except Exception:  # noqa: BLE001
            c = DEFAULT_CTX_TOKENS
        st = {"ctx": c, "calls": 0, "over_calls": 0, "max_est_tokens": 0}
    st["actual_calls"] = int(st.get("actual_calls") or 0) + 1
    st["max_actual_prompt_tokens"] = max(
        int(st.get("max_actual_prompt_tokens") or 0), pt)
    st["max_actual_total_tokens"] = max(
        int(st.get("max_actual_total_tokens") or 0), pt + ct)
    owner.prompt_budget_stats = st
    return st


def _int(v) -> int:
    try:
        return int(v or 0)
    except (TypeError, ValueError):
        return 0
