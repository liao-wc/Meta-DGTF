#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Blind model-judge evaluation of CADF context pruning (30 cases).

Both answers are generated from the same model; a judge sees A/B in randomized
order with a reference answer. The judge does not know which is baseline.
"""
import argparse
import json
import random
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import context_ab_experiment as ab  # noqa: E402


def judge(question, reference, a_text, b_text, order):
    prompt = (
        "You are a strict grader. Question: " + question + "\n"
        "Reference answer: " + reference + "\n"
        "Answer A: " + a_text + "\n"
        "Answer B: " + b_text + "\n"
        "Score each answer 0-5 for correctness against the reference. "
        "Reply ONLY compact JSON: "
        '{"score_a":0-5,"score_b":0-5,"winner":"A|B|tie"}'
    )
    body = {"model": ab.REMOTE_MODEL, "temperature": 0, "max_tokens": 80,
            "messages": [{"role": "user", "content": prompt}]}
    import urllib.request
    headers = {"Content-Type": "application/json"}
    if ab.REMOTE_KEY:
        headers["Authorization"] = "Bearer " + ab.REMOTE_KEY
    req = urllib.request.Request(
        ab.REMOTE_BASE,
        data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
        headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=120) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    txt = (data.get("choices") or [{}])[0].get("message", {}).get("content", "")
    txt = str(txt).strip()
    try:
        start = txt.find("{")
        end = txt.rfind("}")
        obj = json.loads(txt[start:end + 1])
        return {"score_a": int(obj.get("score_a") or 0),
                "score_b": int(obj.get("score_b") or 0),
                "winner": str(obj.get("winner") or "tie")}
    except Exception:
        return {"score_a": 0, "score_b": 0, "winner": "tie",
                "raw": txt[:120]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json-out", default="docs/context_ab_blind_latest.json")
    args = ap.parse_args()
    ab._remote_config()
    full, records = ab.build_data()
    cases = []
    for rid, label, expect in ab.FACTS:
        for ph in ab.PHRASINGS:
            cases.append((rid, ph.format(rid=rid, label=label), expect))
    rows = []
    for rid, q, expect in cases:
        base = ab.ask(full, q)
        prune = ab.ask(records[rid], q)
        # randomize A/B order per case, deterministic by question
        order = "ab" if sum(ord(c) for c in q) % 2 == 0 else "ba"
        if order == "ab":
            a_text, b_text = base["answer"], prune["answer"]
        else:
            a_text, b_text = prune["answer"], base["answer"]
        j = judge(q, expect, a_text, b_text, order)
        score_base = j["score_a"] if order == "ab" else j["score_b"]
        score_prune = j["score_b"] if order == "ab" else j["score_a"]
        win = j["winner"]
        if win == "tie":
            winner = "tie"
        elif (win == "A" and order == "ab") or (win == "B" and order == "ba"):
            winner = "baseline"
        else:
            winner = "pruned"
        rows.append({
            "id": rid, "question": q, "expected": expect,
            "order": order,
            "baseline_answer": base["answer"][:120],
            "pruned_answer": prune["answer"][:120],
            "baseline_score": score_base, "pruned_score": score_prune,
            "winner": winner,
        })
    n = len(rows)
    out = {
        "schema": "dgtf.cadf_blind.v1",
        "ts": time.time(), "model": ab.REMOTE_MODEL,
        "cases_n": n,
        "baseline_avg": round(sum(r["baseline_score"] for r in rows) / n, 2),
        "pruned_avg": round(sum(r["pruned_score"] for r in rows) / n, 2),
        "baseline_wins": sum(1 for r in rows if r["winner"] == "baseline"),
        "pruned_wins": sum(1 for r in rows if r["winner"] == "pruned"),
        "ties": sum(1 for r in rows if r["winner"] == "tie"),
        "judge": "same-model blind A/B with reference; not human",
        "rows": rows,
        "conclusion": ("cadf_blind_not_worse"
                       if (sum(r["pruned_score"] for r in rows)
                           >= sum(r["baseline_score"] for r in rows))
                       else "needs_human_review"),
    }
    p = Path(args.json_out)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: out[k] for k in (
        "cases_n", "baseline_avg", "pruned_avg", "baseline_wins",
        "pruned_wins", "ties", "conclusion")}, ensure_ascii=False, indent=2))
    print("JSON_OUT", str(p))
    return 0 if out["conclusion"] == "cadf_blind_not_worse" else 1


if __name__ == "__main__":
    raise SystemExit(main())
