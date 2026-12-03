# -*- coding: utf-8 -*-
"""缓存命中策略：稳定前缀、前缀复用统计、DeepSeek KV cache 读数。

DeepSeek API 的 prefix cache 按「完全相同的前缀 token」命中；因此：
  · 固定 system 指令在前；
  · 稳定记忆块紧随其后；
  · 时间、用户本轮问题等易变内容放最后；
  · 前缀哈希用于本地复用率统计。
"""
from __future__ import annotations

import hashlib
import threading

_LOCK = threading.Lock()
_PREFIX = {"seen": 0, "reused": 0, "hashes": {}}


def prefix_hash(system: str, memory: str = "") -> str:
    raw = (str(system or "") + "\x00" + str(memory or "")).encode("utf-8")
    return hashlib.sha1(raw).hexdigest()[:16]


def observe_prefix(system: str, memory: str = "") -> dict:
    h = prefix_hash(system, memory)
    with _LOCK:
        rows = _PREFIX["hashes"]
        reused = h in rows
        rows[h] = int(rows.get(h) or 0) + 1
        _PREFIX["seen"] += 1
        if reused:
            _PREFIX["reused"] += 1
        count = rows[h]
    return {"prefix_hash": h, "prefix_reused": reused, "prefix_count": count}


def stable_prompt(system: str, memory: str = "", volatile: str = "") -> str:
    """固定前缀：system + memory + 易变内容。"""
    parts = [str(system or "").rstrip()]
    if memory:
        parts.append(str(memory).rstrip())
    if volatile:
        parts.append(str(volatile).rstrip())
    return "\n\n".join(p for p in parts if p)


def local_prefix_stats() -> dict:
    with _LOCK:
        seen = int(_PREFIX["seen"])
        reused = int(_PREFIX["reused"])
    return {"prefix_seen": seen, "prefix_reused": reused,
            "prefix_reuse_rate": round(reused / seen, 4) if seen else 0.0}


def cache_report() -> dict:
    try:
        from dgtf_engine.sa.llm import cache_stats as _llm_cache_stats
        llm = dict(_llm_cache_stats())
    except Exception:
        llm = {}
    hit = int(llm.get("hit") or 0)
    miss = int(llm.get("miss") or 0)
    total = hit + miss
    out = dict(llm)
    out.update(local_prefix_stats())
    out["hit_rate"] = round(hit / total, 4) if total else 0.0
    out["estimated_saved_tokens"] = hit
    return out
