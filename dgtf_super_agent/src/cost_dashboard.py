# -*- coding: utf-8 -*-
"""LLM 成本看板：轻量 usage 账本 + 今日聚合，不记录 prompt 内容。"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path


def _root():
    return Path(__file__).resolve().parents[2]


def _usage_dir(root=None):
    override = str(os.getenv("DGTF_USAGE_DIR", "") or "").strip()
    if override:
        return Path(override)
    return Path(root or _root()) / "dgtf_memory" / "cache" / "llm_usage"



_CURRENT_IDS_CACHE = {}


def _current_ids(root=None):
    base = Path(root or _root())
    key = str(base.resolve())
    now = time.time()
    rec = _CURRENT_IDS_CACHE.get(key)
    if rec and now - rec[0] < 2.0:
        return rec[1], rec[2]
    sid = str(os.getenv("DGTF_LLM_SESSION_ID", "") or "").strip()
    cid = ""
    try:
        p = base / "dgtf_memory" / "dsh_current_pin.json"
        if p.is_file():
            sid = sid or str((json.loads(p.read_text(encoding="utf-8")) or {}).get("session_id") or "")
        a = base / "dgtf_memory" / "dsh_active_conversation.json"
        if a.is_file():
            cid = str((json.loads(a.read_text(encoding="utf-8")) or {}).get("conversation_id") or "")
    except Exception:
        pass
    _CURRENT_IDS_CACHE[key] = (now, sid, cid)
    return sid, cid

def record_usage(model, usage, remote=None, root=None):
    if str(os.getenv("DGTF_USAGE_LOG", "1")).lower() in ("0", "false", "off", "no"):
        return
    try:
        usage = dict(usage or {})
        if not usage:
            return
        day = time.strftime("%Y-%m-%d")
        _sid, _cid = _current_ids(root)
        row = {
            "ts": int(time.time()),
            "day": day,
            "model": str(model or ""),
            "session_id": _sid,
            "conversation_id": _cid,
            "remote": bool(remote),
            "prompt_tokens": int(usage.get("prompt_tokens") or 0),
            "completion_tokens": int(usage.get("completion_tokens") or 0),
            "total_tokens": int(usage.get("total_tokens") or 0),
            "cache_hit_tokens": int(usage.get("prompt_cache_hit_tokens") or 0),
            "cache_miss_tokens": int(usage.get("prompt_cache_miss_tokens") or 0),
        }
        d = _usage_dir(root)
        d.mkdir(parents=True, exist_ok=True)
        path = d / (day + ".jsonl")
        with path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    except Exception:
        pass


# DeepSeek 官方价格（元/百万 tokens，2026-11 官方页面）
# 高峰：北京时间周一至周五 9:00-12:00、14:00-18:00；其余为空闲。
_OFFICIAL_RATES = {
    "flash": {
        "hit_peak": 0.04, "hit_idle": 0.02,
        "in_peak": 2.0, "in_idle": 1.0,
        "out_peak": 8.0, "out_idle": 4.0,
    },
    "pro": {
        "hit_peak": 0.30, "hit_idle": 0.15,
        "in_peak": 9.0, "in_idle": 4.5,
        "out_peak": 27.0, "out_idle": 13.5,
    },
}


def _env_price(name):
    try:
        return float(os.getenv(name, "0") or 0)
    except Exception:
        return 0.0


def _is_peak(ts):
    mode = str(os.getenv("DGTF_PEAK_MODE", "auto") or "auto").lower()
    if mode == "peak":
        return True
    if mode == "idle":
        return False
    try:
        from datetime import datetime, timedelta, timezone
        dt = datetime.fromtimestamp(float(ts), tz=timezone(timedelta(hours=8)))
    except Exception:
        return False
    if dt.weekday() >= 5:
        return False
    minutes = dt.hour * 60 + dt.minute
    return (9 * 60 <= minutes < 12 * 60) or (14 * 60 <= minutes < 18 * 60)


def _row_cost(row):
    hit = int(row.get("cache_hit_tokens") or 0)
    miss = int(row.get("cache_miss_tokens") or 0)
    out = int(row.get("completion_tokens") or 0)
    if not (hit or miss or out):
        return 0.0
    flat = (_env_price("DGTF_PRICE_CACHE_HIT_PER_M"),
            _env_price("DGTF_PRICE_INPUT_PER_M"),
            _env_price("DGTF_PRICE_OUTPUT_PER_M"))
    if any(x > 0 for x in flat):
        return (hit * flat[0] + miss * flat[1] + out * flat[2]) / 1_000_000.0
    model = str(row.get("model") or "").lower()
    rates = _OFFICIAL_RATES["pro"] if "pro" in model else _OFFICIAL_RATES["flash"]
    peak = _is_peak(row.get("ts") or time.time())
    suffix = "peak" if peak else "idle"
    return (hit * rates["hit_" + suffix]
            + miss * rates["in_" + suffix]
            + out * rates["out_" + suffix]) / 1_000_000.0


def _summary(rows, configured):
    calls = len(rows)
    prompt = sum(int(r.get("prompt_tokens") or 0) for r in rows)
    completion = sum(int(r.get("completion_tokens") or 0) for r in rows)
    hit = sum(int(r.get("cache_hit_tokens") or 0) for r in rows)
    miss = sum(int(r.get("cache_miss_tokens") or 0) for r in rows)
    remote = sum(1 for r in rows if r.get("remote"))
    models = {}
    for r in rows:
        name = str(r.get("model") or "unknown")
        models[name] = int(models.get(name) or 0) + 1
    cost = sum(_row_cost(r) for r in rows) if configured else 0.0
    return {
        "calls": calls,
        "remote_calls": remote,
        "prompt_tokens": prompt,
        "completion_tokens": completion,
        "total_tokens": prompt + completion,
        "cache_hit_tokens": hit,
        "cache_miss_tokens": miss,
        "cache_hit_rate": round(hit / (hit + miss), 4) if (hit + miss) else 0.0,
        "estimated_cost": round(cost, 4) if configured else None,
        "models": models,
    }


def dashboard(root=None, day=None, session_id=None):
    day = str(day or time.strftime("%Y-%m-%d"))
    path = _usage_dir(root) / (day + ".jsonl")
    rows = []
    try:
        if path.is_file():
            for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
                try:
                    row = json.loads(line)
                except Exception:
                    continue
                if isinstance(row, dict):
                    rows.append(row)
    except Exception:
        pass
    configured = str(os.getenv("DGTF_PRICE_MODE", "official")
                     or "official").lower() not in ("0", "off", "false", "none")
    _sid, _cid = _current_ids(root)
    if session_id:
        _sid = str(session_id)
    current_rows = [r for r in rows
                    if _sid and str(r.get("session_id") or "") == _sid]
    global_sum = _summary(rows, configured)
    current_sum = _summary(current_rows, configured)
    sessions = {}
    for r in rows:
        s = str(r.get("session_id") or "unattributed")
        sessions[s] = int(sessions.get(s) or 0) + 1
    try:
        from dgtf_engine.sa.llm import budget_stats
        budget = budget_stats()
    except Exception:
        budget = {}
    out = {
        "ok": True,
        "day": day,
        "price_configured": configured,
        "pricing_source": ("deepseek-official-2026-11"
                           if configured else "off"),
        "peak_mode": str(os.getenv("DGTF_PEAK_MODE", "auto") or "auto"),
        "currency": "CNY",
        "current_session_id": _sid,
        "current_conversation_id": _cid,
        "current": current_sum,
        "sessions": sessions,
        "budget": budget,
    }
    # 兼容旧字段：顶层仍表示“今日全局”。
    out.update(global_sum)
    return out
