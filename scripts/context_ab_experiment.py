#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Controlled CADF-style context-pruning A/B on the local model.

Baseline: full synthetic context.
Pruned: only the retrieved evidence segment for the question.
Same model, same questions, temperature 0. Measures correctness and tokens.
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
BASE = "http://127.0.0.1:8773/v1/chat/completions"
MODEL = "local"
NL = chr(10)
PROVIDER = "local"
REMOTE_BASE = ""
REMOTE_KEY = ""
REMOTE_MODEL = "deepseek-flash"


def _remote_config():
    global REMOTE_BASE, REMOTE_KEY, REMOTE_MODEL
    try:
        from dgtf_app import llm_credentials as lc
        REMOTE_KEY = str(lc.api_key() or "")
        base = str(lc.base_url() or "https://api.deepseek.com/v1").rstrip("/")
        REMOTE_BASE = base + "/chat/completions"
        REMOTE_MODEL = str(lc.model() or "deepseek-flash")
    except Exception:
        REMOTE_BASE = ""
        REMOTE_KEY = ""


def build_data():
    filler = ["Background filler sentence %d about unrelated industry context." % i
              for i in range(80)]
    needles = {
        "N-731": "Fact: 2026 October CPI year-over-year rose 0.7 percent.",
        "N-918": "Fact: 2026 October PPI year-over-year rose 5.7 percent.",
        "N-245": "Fact: 2026 October goods export year-over-year grew 6.2 percent.",
    }
    ctx = []
    for i in range(120):
        ctx.append(filler[i % len(filler)])
        if i == 30:
            ctx.append("Record N-731. " + needles["N-731"])
        if i == 60:
            ctx.append("Record N-918. " + needles["N-918"])
        if i == 90:
            ctx.append("Record N-245. " + needles["N-245"])
    return NL.join(ctx), needles


def ask(context, question):
    if PROVIDER == "remote":
        _remote_config()
    endpoint = REMOTE_BASE if PROVIDER == "remote" else BASE
    model = REMOTE_MODEL if PROVIDER == "remote" else MODEL
    body = {"model": model, "temperature": 0, "max_tokens": 64,
            "messages": [
                {"role": "system",
                 "content": "Answer only from the supplied context; say unknown if absent."},
                {"role": "user",
                 "content": "Context:" + NL + context + NL + NL + "Question: " + question},
            ]}
    headers = {"Content-Type": "application/json"}
    if PROVIDER == "remote" and REMOTE_KEY:
        headers["Authorization"] = "Bearer " + REMOTE_KEY
    req = urllib.request.Request(
        endpoint, data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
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
    ap.add_argument("--provider", default="remote", choices=["remote", "local"])
    a = ap.parse_args()
    global PROVIDER
    PROVIDER = a.provider
    full, needles = build_data()
    cases = [
        ("N-731", "What is the 2026 October CPI year-over-year rate in record N-731?", "0.7"),
        ("N-918", "What is the 2026 October PPI year-over-year rate in record N-918?", "5.7"),
        ("N-245", "What is the 2026 October goods export growth in record N-245?", "6.2"),
    ]
    rows = []
    for key, q, expect in cases:
        m = re.search(r"(Record " + re.escape(key) + r"\. [^" + NL + r"]+)", full)
        seg = m.group(1) if m else needles.get(key, "")
        base = ask(full, q)
        prune = ask(seg, q)
        rows.append({
            "id": key, "question": q, "expected": expect,
            "baseline_ok": expect in base["answer"],
            "pruned_ok": expect in prune["answer"],
            "baseline_answer": base["answer"][:160],
            "pruned_answer": prune["answer"][:160],
            "baseline_tokens": base["usage"],
            "pruned_tokens": prune["usage"],
            "baseline_wall_s": base["wall_s"],
            "pruned_wall_s": prune["wall_s"],
        })
    def total(row, key):
        u = row.get(key) or {}
        return int(u.get("total_tokens") or 0)
    b_tok = sum(total(r, "baseline_tokens") for r in rows)
    p_tok = sum(total(r, "pruned_tokens") for r in rows)
    out = {
        "schema": "dgtf.cadf_ab.v1", "ts": time.time(),
        "provider": PROVIDER,
        "model": (REMOTE_MODEL if PROVIDER == "remote" else MODEL),
        "context_chars": len(full), "cases": rows,
        "baseline_ok": sum(1 for r in rows if r["baseline_ok"]),
        "pruned_ok": sum(1 for r in rows if r["pruned_ok"]),
        "baseline_tokens": b_tok, "pruned_tokens": p_tok,
        "token_reduction_pct": round((1 - p_tok / b_tok) * 100, 1) if b_tok else 0,
        "conclusion": ("cadf_equivalent_correct"
                       if all(r["baseline_ok"] and r["pruned_ok"] for r in rows)
                       else "needs_review"),
    }
    p = Path(a.json_out)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=2)[:5000])
    print("JSON_OUT", str(p))
    return 0 if out["conclusion"] == "cadf_equivalent_correct" else 1


if __name__ == "__main__":
    raise SystemExit(main())
