# -*- coding: utf-8 -*-
"""本地 35B 端点的提示词上下文预算（唯一实现）。

实测（2026-12-26，qwen3.6-35b-a3b，n_ctx=16384）：中文提示词约
3 tokens/字；外部验证 guardian 的 q/ans/summary 拼接曾达 17037 tokens
⇒ HTTP 400 exceeds context size，AI 双评也逼近 15794 tokens。
本模块把「上下文预算 + 裁剪优先级」收成一处，供 external_pipeline 与
answer_at_stop 共用；云端端点不受影响。
"""
from __future__ import annotations

import json
import os
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
DEFAULT_CTX_TOKENS = 16384
TOKENS_PER_CHAR = 3             # 中文上界（实测 2.9~3.1 tokens/字）
DEFAULT_RESERVE_TOKENS = 2048   # chat template + max_tokens + 安全余量
MIN_CHARS = 400


_CFG_CTX_CACHE = {"mtime": None, "val": None}

# ★ [V2.4.32] 服务端实测窗口（由引擎 LLM.__init__ 通过 set_server_ctx 写入）。
#   纯模块调用（未实例化引擎）时保持空，保证既有判据确定性。
_SERVER_CTX = {"url": None, "n": None, "source": "config"}
_PROBE_CACHE = {"props_url": None, "n": None, "ts": 0.0}
_PROBE_TTL_S = 300.0


def _config_local_url():
    try:
        import yaml
        cfg = yaml.safe_load((ROOT / "dgtf_config.yaml").read_text(
            encoding="utf-8")) or {}
        return ((cfg.get("api") or {}).get("local_llm") or {}).get("url")
    except Exception:  # noqa: BLE001
        return None


def _props_url(base_url=None, env=None):
    e = env if env is not None else os.environ
    u = str(base_url or e.get("DGTF_LOCAL_LLM_URL")
            or _config_local_url() or "http://127.0.0.1:8080/v1").strip().rstrip("/")
    if u.endswith("/v1"):
        u = u[:-3]
    return u + "/props"


def probe_server_ctx(base_url=None, timeout=1.5, env=None):
    '''从 llama-server /props 读 default_generation_settings.n_ctx；失败返回 None。

    带 300s 缓存，避免每次实例化 LLM 都打一次网络；绝不抛异常。
    '''
    props = _props_url(base_url, env)
    now = time.monotonic()
    if (_PROBE_CACHE["props_url"] == props and _PROBE_CACHE["n"]
            and now - _PROBE_CACHE["ts"] < _PROBE_TTL_S):
        return _PROBE_CACHE["n"]
    try:
        with urllib.request.urlopen(props, timeout=timeout) as r:
            data = json.loads(r.read().decode("utf-8"))
        dgs = data.get("default_generation_settings") or {}
        raw = dgs.get("n_ctx")
        if raw is None:
            raw = data.get("n_ctx")
        n = int(raw)
        if n < 1024:
            return None
        _PROBE_CACHE.update({"props_url": props, "n": n, "ts": now})
        return n
    except Exception:  # noqa: BLE001
        return None


def set_server_ctx(n, url=None):
    '''写入引擎实测到的服务端窗口（None 清空）；返回校准读数。'''
    try:
        v = int(n)
    except (TypeError, ValueError):
        v = 0
    _SERVER_CTX.update({"url": url,
                        "n": v if v >= 1024 else None,
                        "source": "server" if v >= 1024 else "config"})
    return server_ctx_info()


def server_ctx_info():
    '''产物可读的窗口校准来源（服务端 / 配置 / 显式 env）。'''
    env = os.environ if os.environ.get("DGTF_EXTERNAL_AI_CTX") else {}
    cfg_raw = _config_ctx()
    try:
        cfg_n = int(str(cfg_raw or DEFAULT_CTX_TOKENS))
    except (TypeError, ValueError):
        cfg_n = DEFAULT_CTX_TOKENS
    srv = _SERVER_CTX.get("n")
    if env.get("DGTF_EXTERNAL_AI_CTX"):
        src = "env"
    elif srv and srv < cfg_n:
        src = "server"
    else:
        src = "config"
    return {"server_ctx": srv, "config_ctx": cfg_n,
            "effective_ctx": ctx_tokens(), "ctx_source": src,
            "url": _SERVER_CTX.get("url")}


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
    """本地端点上下文窗口：env DGTF_EXTERNAL_AI_CTX > min(config, 服务端 n_ctx) > 16384。"""
    e = env if env is not None else os.environ
    raw = e.get("DGTF_EXTERNAL_AI_CTX")
    if raw:
        try:
            return max(1024, int(str(raw)))
        except (TypeError, ValueError):
            return max(1024, DEFAULT_CTX_TOKENS)
    try:
        n = int(str(_config_ctx() or DEFAULT_CTX_TOKENS))
    except (TypeError, ValueError):
        n = DEFAULT_CTX_TOKENS
    srv = _SERVER_CTX.get("n")
    if srv and int(srv) > 0 and int(srv) < n:
        n = int(srv)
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
    srv = _SERVER_CTX.get("n")
    if srv:
        st["server_ctx"] = int(srv)
        st["ctx_source"] = ("env" if os.environ.get("DGTF_EXTERNAL_AI_CTX")
                            else ("server" if int(srv) <= c else "config"))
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
