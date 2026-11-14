#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Independent blind judge (deepseek-reasoner) over saved CADF A/B answers.

Reads docs/context_ab_blind_latest.json rows (already generated model answers),
randomizes A/B per case, and asks a different model to score both against the
reference answer. No new answer generation.
"""
import argparse
import json
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from dgtf_app import llm_credentials as lc  # noqa: E402

SRC = ROOT / "docs" / "context_ab_blind_latest.json"
OUT = ROOT / "docs" / "context_ab_independent_judge.json"
JUDGE_MODEL = "deepseek-reasoner"


def ask_judge(question, reference, a_text, b_text):
    key = str(lc.api_key() or "")
    base = str(lc.base_url() or "https://api.deepseek.com/v1").rstrip("/")
    prompt = (
        "You are an independent strict grader. Question: " + question + "\n"
        "Reference answer: " + reference + "\n"
        "Answer A: " + a_text + "\n"
        "Answer B: " + b_text + "\n"
        "Score each answer 0-5 for correctness against the reference. "
        "Reply ONLY compact JSON: "
        '{"score_a":0-5,"score_b":0-5,"winner":"A|B|tie"}'
    )
    body = {"model": JUDGE_MODEL, "temperature": 0, "max_tokens": 200,
            "messages": [{"role": "user", "content": prompt}]}
    headers = {"Content-Type": "application/json"}
    if key:
        headers["Authorization"] = "Bearer " + key
    req = urllib.request.Request(
        base + "/chat/completions",
        data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
        headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=180) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    txt = str((data.get("choices") or [{}])[0].get(
        "message", {}).get("content", "")).strip()
    try:
        start, end = txt.find("{"), txt.rfind("}")
        obj = json.loads(txt[start:end + 1])
        return {"score_a": int(obj.get("score_a") or 0),
                "score_b": int(obj.get("score_b") or 0),
                "winner": str(obj.get("winner") or "tie")}
    except Exception:
        return {"score_a": 0, "score_b": 0, "winner": "tie",
                "raw": txt[:200]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json-out", default=str(OUT))
    a = ap.parse_args()
    src = json.loads(SRC.read_text(encoding="utf-8"))
    rows = src.get("rows") or []
    out_rows = []
    for i, row in enumerate(rows):
        order = "ab" if i % 2 == 0 else "ba"
        base = str(row.get("baseline_answer") or "")
        prune = str(row.get("pruned_answer") or "")
        a_text, b_text = (base, prune) if order == "ab" else (prune, base)
        j = ask_judge(str(row.get("question") or ""),
                      str(row.get("expected") or ""), a_text, b_text)
        score_base = j["score_a"] if order == "ab" else j["score_b"]
        score_prune = j["score_b"] if order == "ab" else j["score_a"]
        win = j["winner"]
        if win == "tie":
            winner = "tie"
        elif (win == "A" and order == "ab") or (win == "B" and order == "ba"):
            winner = "baseline"
        else:
            winner = "pruned"
        out_rows.append({"case_id": row.get("id"), "order": order,
                         "baseline_score": score_base,
                         "pruned_score": score_prune,
                         "winner": winner})
    n = len(out_rows) or 1
    out = {"schema": "dgtf.cadf_independent_judge.v1",
           "ts": time.time(), "judge_model": JUDGE_MODEL,
           "cases_n": len(out_rows),
           "baseline_avg": round(sum(r["baseline_score"] for r in out_rows) / n, 2),
           "pruned_avg": round(sum(r["pruned_score"] for r in out_rows) / n, 2),
           "baseline_wins": sum(1 for r in out_rows if r["winner"] == "baseline"),
           "pruned_wins": sum(1 for r in out_rows if r["winner"] == "pruned"),
           "ties": sum(1 for r in out_rows if r["winner"] == "tie"),
           "rows": out_rows,
           "judge": "independent model (different from answer model); not human",
           "conclusion": ("cadf_independent_not_worse"
                          if sum(r["pruned_score"] for r in out_rows)
                          >= sum(r["baseline_score"] for r in out_rows)
                          else "needs_human_review")}
    Path(a.json_out).write_text(json.dumps(out, ensure_ascii=False, indent=2),
                                encoding="utf-8")
    print(json.dumps({k: out[k] for k in (
        "cases_n", "baseline_avg", "pruned_avg", "baseline_wins",
        "pruned_wins", "ties", "conclusion")}, ensure_ascii=False, indent=2))
    return 0 if out["conclusion"] == "cadf_independent_not_worse" else 1


if __name__ == "__main__":
    raise SystemExit(main())
