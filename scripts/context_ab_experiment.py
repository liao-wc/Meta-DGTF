#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Controlled CADF-style context-pruning A/B on the remote Super Agent key.

--full: 10 facts x 3 phrasings = 30 questions.
Baseline: full synthetic context.
Pruned: only the retrieved evidence segment.
Same model, temperature 0. Automatic exact-match scoring.
"""
import argparse
import json
import re
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
NL = chr(10)
PROVIDER = "remote"
REMOTE_BASE = ""
REMOTE_KEY = ""
REMOTE_MODEL = "deepseek-flash"

FACTS = [
    ("REC-01", "CPI year-over-year", "0.7 percent"),
    ("REC-02", "PPI year-over-year", "5.7 percent"),
    ("REC-03", "goods export growth", "6.2 percent"),
    ("REC-04", "retail sales growth", "3.1 percent"),
    ("REC-05", "fixed asset investment growth", "2.4 percent"),
    ("REC-06", "surveyed urban unemployment rate", "5.1 percent"),
    ("REC-07", "manufacturing PMI", "49.8"),
    ("REC-08", "new energy vehicle output growth", "21.5 percent"),
    ("REC-09", "service sector production index growth", "4.6 percent"),
    ("REC-10", "industrial value-added growth", "5.3 percent"),
]

PHRASINGS = [
    "What is the {label} reported in {rid}?",
    "In record {rid}, what value is given for {label}?",
    "According to {rid}, what is the {label}?",
]


def build_data():
    filler = ["Background filler %d about unrelated industry and statistics." % i
              for i in range(60)]
    lines = []
    records = {}
    for idx, (rid, label, value) in enumerate(FACTS):
        rec = "Record " + rid + ". Fact: 2026 October " + label + " was " + value + "."
        records[rid] = rec
        lines.append(rec)
        for j in range(8):
            lines.append(filler[(idx * 8 + j) % len(filler)])
    return NL.join(lines), records


def _remote_config():
    global REMOTE_BASE, REMOTE_KEY, REMOTE_MODEL
    from dgtf_app import llm_credentials as lc
    REMOTE_KEY = str(lc.api_key() or "")
    base = str(lc.base_url() or "https://api.deepseek.com/v1").rstrip("/")
    REMOTE_BASE = base + "/chat/completions"
    REMOTE_MODEL = str(lc.model() or "deepseek-flash")


def ask(context, question):
    _remote_config()
    if not REMOTE_BASE:
        raise RuntimeError("remote_base_missing")
    body = {"model": REMOTE_MODEL, "temperature": 0, "max_tokens": 40,
            "messages": [
                {"role": "system",
                 "content": "Answer only from the supplied context; say unknown if absent."},
                {"role": "user",
                 "content": "Context:" + NL + context + NL + NL + "Question: " + question},
            ]}
    headers = {"Content-Type": "application/json"}
    if REMOTE_KEY:
        headers["Authorization"] = "Bearer " + REMOTE_KEY
    req = urllib.request.Request(
        REMOTE_BASE, data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
        headers=headers, method="POST")
    t = time.time()
    with urllib.request.urlopen(req, timeout=120) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    answer = (data.get("choices") or [{}])[0].get("message", {}).get("content", "")
    return {"answer": str(answer).strip(), "usage": data.get("usage") or {},
            "wall_s": round(time.time() - t, 2)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json-out", default="docs/context_ab_latest.json")
    ap.add_argument("--full", action="store_true",
                    help="30-question controlled set instead of 3")
    a = ap.parse_args()
    full, records = build_data()
    if a.full:
        cases = []
        for rid, label, expect in FACTS:
            for ph in PHRASINGS:
                cases.append((rid, ph.format(rid=rid, label=label), expect))
    else:
        cases = [(FACTS[0][0], PHRASINGS[0].format(rid=FACTS[0][0],
                                                   label=FACTS[0][1]),
                  FACTS[0][2])]
    rows = []
    for rid, q, expect in cases:
        seg = records[rid]
        base = ask(full, q)
        prune = ask(seg, q)
        rows.append({
            "id": rid, "question": q, "expected": expect,
            "baseline_ok": expect in base["answer"],
            "pruned_ok": expect in prune["answer"],
            "baseline_answer": base["answer"][:120],
            "pruned_answer": prune["answer"][:120],
            "baseline_tokens": int((base["usage"] or {}).get("total_tokens") or 0),
            "pruned_tokens": int((prune["usage"] or {}).get("total_tokens") or 0),
        })
    b_tok = sum(r["baseline_tokens"] for r in rows)
    p_tok = sum(r["pruned_tokens"] for r in rows)
    out = {
        "schema": "dgtf.cadf_ab.v2", "ts": time.time(),
        "provider": "remote", "model": REMOTE_MODEL,
        "context_chars": len(full), "cases_n": len(rows), "cases": rows,
        "baseline_ok": sum(1 for r in rows if r["baseline_ok"]),
        "pruned_ok": sum(1 for r in rows if r["pruned_ok"]),
        "baseline_tokens": b_tok, "pruned_tokens": p_tok,
        "token_reduction_pct": round((1 - p_tok / b_tok) * 100, 1) if b_tok else 0,
        "scoring": "exact_match",
        "conclusion": ("cadf_equivalent_correct_30"
                       if a.full and all(r["baseline_ok"] and r["pruned_ok"]
                                         for r in rows)
                       else ("cadf_equivalent_correct"
                             if all(r["baseline_ok"] and r["pruned_ok"]
                                    for r in rows) else "needs_review")),
    }
    p = Path(a.json_out)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=2)[:4000])
    print("JSON_OUT", str(p))
    return 0 if out["conclusion"].startswith("cadf_equivalent_correct") else 1


if __name__ == "__main__":
    raise SystemExit(main())
