# -*- coding: utf-8 -*-
"""按 DeepSeek 官方计费规则估算单跑成本。

官方规则（2026-11-03 抓取）：
- deepseek-flash 输入缓存命中/未命中、输出分别计价；
- 高峰/空闲双价；北京时间周一至周五 9-12、14-18 为高峰；
- Search/Fetch 每 1000 次成功请求 5 元。

当前 packed 只稳定记录总 llm_tokens 与 search/fetch 次数；如果没有
prompt_cache_hit / prompt_cache_miss / output token 明细，本工具输出
官方口径的**成本区间**，不伪造精确值。
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
RATES = ROOT / "docs" / "cost_official_rates_20261103.json"
TZ = dt.timezone(dt.timedelta(hours=8), "Asia/Shanghai")


def _peak(at: dt.datetime) -> bool:
    if at.weekday() >= 5:
        return False
    hm = at.hour * 60 + at.minute
    return (9 * 60 <= hm < 12 * 60) or (14 * 60 <= hm < 18 * 60)


def _rate(model: str, kind: str, peak: bool) -> float:
    d = json.loads(RATES.read_text(encoding="utf-8"))
    m = (d.get("models") or {}).get(model) or {}
    return float((m.get(kind) or {}).get("peak" if peak else "offpeak") or 0)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--packed", default="")
    ap.add_argument("--model", default="deepseek-flash")
    ap.add_argument("--at", default="", help="ISO 时间；缺省用当前时间")
    ap.add_argument("--cache-hit", type=int, default=None)
    ap.add_argument("--cache-miss", type=int, default=None)
    ap.add_argument("--output-tokens", type=int, default=None)
    ap.add_argument("--search-calls", type=int, default=None)
    ap.add_argument("--fetch-calls", type=int, default=None)
    a = ap.parse_args(argv)
    at = dt.datetime.fromisoformat(a.at) if a.at else dt.datetime.now(TZ)
    if at.tzinfo is None:
        at = at.replace(tzinfo=TZ)
    peak = _peak(at.astimezone(TZ))
    total = 0
    search = 0
    fetch = 0
    fetch_fails = 0
    if a.packed:
        d = json.loads(Path(a.packed).read_text(encoding="utf-8", errors="replace"))
        total = int(d.get("llm_tokens") or 0)
        au = d.get("api_usage") or {}
        search = int(au.get("search_calls") or 0)
        fetch = int(au.get("fetch_calls") or 0)
        fetch_fails = int(au.get("fetch_fails") or 0)
        # V2.2.125+ 已记录官方分项；旧 packed 只有总量。
        if a.cache_hit is None and au.get("prompt_cache_hit_tokens") is not None:
            a.cache_hit = int(au.get("prompt_cache_hit_tokens") or 0)
        if a.cache_miss is None and au.get("prompt_cache_miss_tokens") is not None:
            a.cache_miss = int(au.get("prompt_cache_miss_tokens") or 0)
        if a.output_tokens is None and au.get("completion_tokens") is not None:
            a.output_tokens = int(au.get("completion_tokens") or 0)
    if a.search_calls is not None:
        search = a.search_calls
    if a.fetch_calls is not None:
        fetch = a.fetch_calls
    search_success = max(0, search)
    fetch_success = max(0, fetch - fetch_fails)
    search_cost = search_success / 1000.0 * 5.0
    fetch_cost = fetch_success / 1000.0 * 5.0
    split = (a.cache_hit is not None or a.cache_miss is not None
             or a.output_tokens is not None)
    if split:
        hit = int(a.cache_hit or 0)
        miss = int(a.cache_miss or 0)
        out = int(a.output_tokens or 0)
        if not total:
            total = hit + miss + out
        token_cost = (
            hit / 1e6 * _rate(a.model, "input_cache_hit", peak)
            + miss / 1e6 * _rate(a.model, "input_cache_miss", peak)
            + out / 1e6 * _rate(a.model, "output", peak)
        )
        out_obj = {
            "exact": True, "peak": peak, "at": at.isoformat(),
            "tokens": {"cache_hit": hit, "cache_miss": miss, "output": out,
                       "total": total},
            "token_cost_cny": round(token_cost, 4),
            "search_calls": search, "search_success": search_success,
            "fetch_calls": fetch, "fetch_fails": fetch_fails,
            "fetch_success": fetch_success,
            "search_cost_cny": round(search_cost, 4),
            "fetch_cost_cny": round(fetch_cost, 4),
            "total_cost_cny": round(token_cost + search_cost + fetch_cost, 4),
            "rates_source": str(RATES),
        }
    else:
        # 没有 split：给出官方口径边界（缓存命中最低，全部输出最高）。
        lo = total / 1e6 * _rate(a.model, "input_cache_hit", peak)
        hi = total / 1e6 * _rate(a.model, "output", peak)
        out_obj = {
            "exact": False, "peak": peak, "at": at.isoformat(),
            "tokens_total": total,
            "token_cost_range_cny": [round(lo, 4), round(hi, 4)],
            "search_calls": search, "search_success": search_success,
            "fetch_calls": fetch, "fetch_fails": fetch_fails,
            "fetch_success": fetch_success,
            "search_cost_cny": round(search_cost, 4),
            "fetch_cost_cny": round(fetch_cost, 4),
            "total_cost_range_cny": [round(lo + search_cost + fetch_cost, 4),
                                     round(hi + search_cost + fetch_cost, 4)],
            "note": "缺少 prompt_cache_hit/miss/output token 明细，只能给官方口径成本区间；需要引擎记录 usage 明细才能精确。",
            "rates_source": str(RATES),
        }
    print(json.dumps(out_obj, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
