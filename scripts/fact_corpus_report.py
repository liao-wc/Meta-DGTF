# -*- coding: utf-8 -*-
"""事实语料战役进度报告（零 API / 零 GPU，只读 outputs/ 与门禁证据）。

用途：replay_guard / process_gate_guard 的数据战役需要多轮真跑，本脚本给出
统一进度读数，便于判断离阈值还差多少、新跑次是否在改善结构。

读数：
  - fact packs 数、standard_all 达标率（离线复算，与 lead_process_gate_audit 同源）
  - audit repaired/unrepaired 行数
  - replay 门证据（docs/fact_replay_20261025.json）answered/gaps_cleared/official
  - 两个门禁脚本的最近判定结果（若有 run 日志/证据 JSON）

用法：
  python scripts/fact_corpus_report.py
  python scripts/fact_corpus_report.py --json docs/fact_corpus_report_latest.json
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "dgtf_engine"))

OUTPUTS = ROOT / "outputs"
PROC_AUDIT = ROOT / "docs" / "process_gate_audit_20261025.json"
REPLAY_EV = ROOT / "docs" / "fact_replay_20261025.json"


def _fact_packs() -> list:
    rows = []
    for f in sorted(glob.glob(str(OUTPUTS / "*.packed.json")), key=os.path.getmtime):
        try:
            d = json.loads(Path(f).read_text(encoding="utf-8", errors="replace"))
        except Exception:  # noqa: BLE001
            continue
        dt = d.get("decision_trace") or {}
        if str(dt.get("question_type")) != "fact":
            continue
        rows.append({"file": os.path.basename(f), "pack": d,
                     "mtime": os.path.getmtime(f)})
    return rows


def _ledger_stats(packs: list) -> dict:
    from dgtf_v2.process_ledger import build_ledger
    ok = 0
    fail = 0
    fail_layers = {}
    unrepaired = 0
    for row in packs:
        d = row["pack"]
        try:
            led = build_ledger(d)
        except Exception:  # noqa: BLE001
            fail += 1
            continue
        if led.get("standard_all") is True:
            ok += 1
        else:
            fail += 1
            for k, v in (led.get("layers") or {}).items():
                if not v.get("standard_ok"):
                    fail_layers[k] = fail_layers.get(k, 0) + 1
        aud = ((d.get("views") or {}).get("1") or {}).get("decidability_audit") or {}
        repaired = sum(1 for r in (aud.get("rows") or [])
                       if isinstance(r, dict) and r.get("issue")
                       and str(r.get("after")) != str(r.get("before")))
        unrepaired += max(0, int(aud.get("bad") or 0) - repaired)
    return {"n": len(packs), "standard_all_true": ok, "standard_all_false": fail,
            "standard_all_ratio": round(ok / len(packs), 3) if packs else 0.0,
            "fail_layers": fail_layers, "audit_unrepaired_rows": unrepaired}


def _replay_evidence() -> dict:
    try:
        d = json.loads(REPLAY_EV.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return {}
    keys = ("answered_now", "gaps_cleared", "official_now", "n_fact_replayed")
    return {k: d.get(k) for k in keys}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default="")
    args = ap.parse_args()
    packs = _fact_packs()
    stats = _ledger_stats(packs)
    out = {
        "schema": "dgtf.fact_corpus_report.v1",
        "fact_packs": stats["n"],
        "process_gate": {
            "standard_all_true": stats["standard_all_true"],
            "standard_all_ratio": stats["standard_all_ratio"],
            "target_ratio": 0.75,
            "audit_unrepaired_rows": stats["audit_unrepaired_rows"],
            "fail_layers": stats["fail_layers"],
            "thresholds": {"n_fact_min": 80, "standard_all_ratio_min": 0.75,
                           "audit_unrepaired_max": 0},
        },
        "replay_gate": {
            **_replay_evidence(),
            # ★ 口径修正：旧绝对阈值（80/15/110）是数百包语料时代标定的；
            #   当前生产语料 ~35 包，改为比例 + 无回归口径（见 lead_offline_fact_replay）。
            "thresholds": {"n_fact_replayed_min": 30, "answered_ratio_min": 0.8,
                           "official_ratio_min": 0.8, "gap_regressions_max": 0,
                           "legacy_absolute": {"answered_now_min": 80,
                                               "gaps_cleared_min": 15,
                                               "official_now_min": 110}},
        },
        "notes": [
            "standard_all 为离线复算（与 lead_process_gate_audit 同源）",
            "replay 读 docs/fact_replay_20261025.json 的最近一次重放结果",
        ],
    }
    print(json.dumps(out, ensure_ascii=False, indent=1))
    if args.json:
        p = ROOT / args.json
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
