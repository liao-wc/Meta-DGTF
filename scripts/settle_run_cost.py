# -*- coding: utf-8 -*-
"""按 DeepSeek 官方单价结算单次真跑成本（结果可审计）。

不读取真实账单；用 packed 中的 prompt cache hit/miss/completion 与官方价目
计算“按官方单价结算”的成本，并写入产物与巡检状态。
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from dgtf_engine.sa.cost_dashboard import _is_peak, _row_cost  # noqa: E402


def _atomic_json(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(path)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--packed", required=True)
    ap.add_argument("--ts", default="", help="运行开始时间，默认 packed mtime")
    ap.add_argument("--model", default="deepseek-chat")
    ap.add_argument("--state", default="dgtf_memory/patrol_state.json")
    ap.add_argument("--out-dir", default="docs/cost_settlements")
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args()
    p = Path(a.packed)
    if not p.is_file():
        print(json.dumps({"ok": False, "error": "packed_not_found"}, ensure_ascii=False))
        return 2
    d = json.loads(p.read_text(encoding="utf-8"))
    # ★ 20261118：脚本原先只认引擎包顶层的 api_usage。巡检真跑走
    #   run_big_spiral_cli.py，产物是 CLI 包装（usage.api_usage），
    #   于是结算恒为 0 token / 0 元并写进 patrol_state —— 静默错账。
    u = d.get("api_usage") or (d.get("usage") or {}).get("api_usage") or {}
    hit = int(u.get("prompt_cache_hit_tokens") or 0)
    miss = int(u.get("prompt_cache_miss_tokens") or 0)
    prompt = int(u.get("prompt_tokens") or 0) or (hit + miss)
    if not miss:
        miss = max(0, prompt - hit)
    out_tokens = int(u.get("completion_tokens") or 0)
    if a.ts:
        try:
            ts = time.mktime(time.strptime(a.ts, "%Y-%m-%d %H:%M:%S"))
        except Exception:
            print(json.dumps({"ok": False, "error": "bad_ts"}, ensure_ascii=False))
            return 2
    else:
        ts = p.stat().st_mtime
    # ★ 2026-12-14 巡检新增：run_id 分账。共享 API key 下，单次跑的成本必须能
    #   按 run_id 归集；否则余额下滑无法判定是巡检、SA 自主循环还是人工跑造成。
    prov = d.get("provenance") or {}
    run_id = str(prov.get("engine_pack_id") or prov.get("run_id")
                 or d.get("engine_pack_id") or "")
    usage = d.get("usage") or {}
    llm_calls = int(usage.get("llm_calls") or d.get("llm_calls") or 0)
    llm_tokens = int(usage.get("llm_tokens") or d.get("llm_tokens") or 0)
    native = usage.get("native_at_stop_usage") or d.get("native_at_stop_usage") or {}
    row = {"ts": ts, "model": a.model, "prompt_tokens": prompt,
           "cache_hit_tokens": hit, "cache_miss_tokens": miss,
           "completion_tokens": out_tokens}
    cost = round(_row_cost(row), 6)
    peak = bool(_is_peak(ts))
    dt = datetime.fromtimestamp(ts, tz=timezone(timedelta(hours=8)))
    settlement = {
        "ok": True, "packed": str(p), "settled_at": datetime.now(
            timezone(timedelta(hours=8))).isoformat(timespec="seconds"),
        "method": "official-deepseek-price-v2026-11",
        "model": a.model, "peak": peak,
        "window_start": dt.isoformat(timespec="seconds"),
        "window_end": (dt + timedelta(seconds=212)).isoformat(timespec="seconds"),
        "tokens": {"prompt": prompt, "cache_hit": hit,
                   "cache_miss": miss, "completion": out_tokens,
                   "total": prompt + out_tokens},
        "cost_cny": cost,
        "currency": "CNY",
        "run_id": run_id,
        "llm_calls_reported": llm_calls,
        "llm_tokens_reported": llm_tokens,
        "native_at_stop_usage": native,
        "note": "按官方单价计算，不是服务商账单；账单以官方控制台为准。",
    }
    out_path = Path(a.out_dir) / (p.stem + ".cost.json")
    if a.write:
        settlement["settlement_file"] = str(out_path)
        _atomic_json(out_path, settlement)
        d["cost_settlement"] = settlement
        tmp = p.with_suffix(p.suffix + ".tmp")
        tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
        tmp.replace(p)
        # run_id 分账账本（幂等）：同一 run_id+packed 只记一次，重复 settle 只更新金额。
        try:
            ledger = Path(a.out_dir) / "ledger.jsonl"
            rec = {"ts": settlement["settled_at"], "window_start": settlement["window_start"],
                   "run_id": run_id or ("packed:" + p.name),
                   "packed": str(p).replace(str(ROOT) + "\\", "").replace("\\", "/"),
                   "model": a.model, "peak": peak,
                   "tokens_total": prompt + out_tokens,
                   "prompt_tokens": prompt, "completion_tokens": out_tokens,
                   "cost_cny": cost,
                   "llm_calls_reported": llm_calls,
                   "llm_tokens_reported": llm_tokens}
            rows = []
            if ledger.is_file():
                for ln in ledger.read_text(encoding="utf-8", errors="replace").splitlines():
                    try:
                        r = json.loads(ln)
                    except Exception:
                        continue
                    if (str(r.get("run_id")) == rec["run_id"]
                            and str(r.get("packed")) == rec["packed"]):
                        continue      # 幂等：同一次跑已有账，替换为新值
                    rows.append(r)
            rows.append(rec)
            ledger.parent.mkdir(parents=True, exist_ok=True)
            tmp_l = ledger.with_name(ledger.name + ".tmp")
            tmp_l.write_text("\n".join(json.dumps(x, ensure_ascii=False)
                                        for x in rows) + "\n", encoding="utf-8")
            tmp_l.replace(ledger)
            settlement["ledger"] = str(ledger)
        except Exception as _le:  # noqa: BLE001
            settlement["ledger_error"] = str(_le)[:200]
        st_path = Path(a.state)
        if st_path.is_file():
            st = json.loads(st_path.read_text(encoding="utf-8"))
            st["last_cost_window_cny"] = cost
            st["last_cost_method"] = "official-deepseek-price-v2026-11"
            st["last_cost_settled_at"] = settlement["settled_at"]
            st["last_cost_peak"] = peak
            _atomic_json(st_path, st)
    print(json.dumps(settlement, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
