# -*- coding: utf-8 -*-
"""remote API 余额探测（只读、免费、带 TTL 缓存）。

为什么需要
----------
RemoteBackend.available() 过去只验"有 key"，不验"卡里有钱"。欠费时 remote
仍被判可用且 quality 最高排链首 → 每次请求先撞一次 402 才降级，浪费时间且
在 timeline 里留下噪声。本模块补上余额这一维。

设计红线
--------
- **探测失败 = 未知，不是不可用**：网络抖动/非 DeepSeek 兼容端点没有
  /user/balance，探测会失败。此时返回 None，available() 保持原行为（不误杀
  真正能用的后端），撞 402 后仍由 dispatch 降级链兜底。只有**明确查到余额
  <= 0** 才让 remote 自报不可用。
- **TTL 缓存**：5 分钟内复用结果，避免每个请求都发一次余额查询。缓存按
  key 指纹隔离（换 key 后不会沿用旧余额结论）。
- **可注入**：check_balance 接受 fetch 函数与时钟，判据零成本模拟各种余额，
  不真联网。
- **只读**：仅 GET /user/balance，不打印 key，不改任何账户状态。
"""
from __future__ import annotations

import hashlib
import json
import os
import ssl
import threading
import time
import urllib.request
from pathlib import Path

DEFAULT_TTL = 300.0
BALANCE_PATH = "/user/balance"
DEFAULT_LOW_CNY = 1.0


def low_threshold() -> float:
    try:
        return max(0.0, float(os.getenv("DGTF_LOW_BALANCE_CNY")
                              or DEFAULT_LOW_CNY))
    except (TypeError, ValueError):
        return DEFAULT_LOW_CNY


def _balance_fields(probe: dict) -> dict:
    """Amount/low flags from a probe without changing usable semantics."""
    probe = probe if isinstance(probe, dict) else {}
    totals = []
    for x in (probe.get("totals") or []):
        try:
            totals.append(float(x))
        except (TypeError, ValueError):
            continue
    amount = max(totals) if totals else None
    th = low_threshold()
    low = bool(amount is not None and amount <= th)
    return {"amount_cny": amount, "low_balance": low,
            "threshold_cny": th}

_lock = threading.RLock()
_cache = {}   # key_fingerprint -> {"at": float, "usable": bool|None, "raw": dict}


def _fingerprint(key: str) -> str:
    return hashlib.sha1(str(key or "").encode("utf-8")).hexdigest()[:12]


def _balance_url(base_url: str) -> str:
    """base_url 可能是 .../v1（OpenAI 兼容），DeepSeek 余额端点在根路径。"""
    b = str(base_url or "https://api.deepseek.com/v1").rstrip("/")
    if b.endswith("/v1"):
        b = b[:-3]
    return b + BALANCE_PATH


def fetch_balance(key: str, base_url: str = "", timeout: float = 8.0) -> dict:
    """真实只读探测。返回 {ok, usable, raw, error}；usable=None 表示未知。"""
    if not key:
        return {"ok": False, "usable": None, "error": "no_key"}
    req = urllib.request.Request(
        _balance_url(base_url), headers={"Authorization": "Bearer " + key})
    try:
        with urllib.request.urlopen(
                req, timeout=max(1.0, float(timeout)),
                context=ssl._create_unverified_context()) as resp:
            raw = json.loads(resp.read().decode("utf-8", "replace"))
        # DeepSeek: {"is_available": bool, "balance_infos":[{"total_balance":"-0.82",...}]}
        infos = raw.get("balance_infos") or []
        totals = []
        for info in infos:
            try:
                totals.append(float(info.get("total_balance") or 0))
            except (TypeError, ValueError):
                continue
        available = raw.get("is_available")
        # 明确不可用，或所有币种余额 <= 0 → 判不可用；否则可用。
        usable = None
        if available is False or (totals and all(x <= 0 for x in totals)):
            usable = False
        elif available is True or (totals and any(x > 0 for x in totals)):
            usable = True
        return {"ok": True, "usable": usable, "raw": raw,
                "totals": totals}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "usable": None,
                "error": "%s: %s" % (type(exc).__name__, str(exc)[:200])}


def check_balance(key: str, base_url: str = "", ttl: float = DEFAULT_TTL,
                  now: float = None, fetch=None, force: bool = False) -> dict:
    """带 TTL 缓存的余额判定。返回 {usable: bool|None, from_cache, ...}。

    usable=True 有钱 / False 欠费 / None 未知（探测失败，不据此剔除后端）。
    """
    now = float(now if now is not None else time.time())
    fp = _fingerprint(key)
    with _lock:
        hit = _cache.get(fp)
        if (not force and hit
                and now - float(hit.get("at") or 0) < float(ttl)):
            _probe = hit.get("probe") or {}
            return {"usable": hit.get("usable"), "from_cache": True,
                    "age_s": round(now - float(hit.get("at") or 0), 1),
                    "probe": _probe, **_balance_fields(_probe)}
    fn = fetch or fetch_balance
    probe = fn(key, base_url) if key else {"ok": False, "usable": None,
                                           "error": "no_key"}
    usable = probe.get("usable")
    with _lock:
        _cache[fp] = {"at": now, "usable": usable, "probe": probe}
    return {"usable": usable, "from_cache": False, "age_s": 0.0,
            "probe": probe, **_balance_fields(probe)}


def snapshot() -> dict:
    """只读缓存快照，供 /api 与判据观测。"""
    with _lock:
        return {"schema": "meta_dgtf.remote_balance.v1",
                "entries": {k: dict(v) for k, v in _cache.items()}}


def clear_cache() -> None:
    with _lock:
        _cache.clear()
