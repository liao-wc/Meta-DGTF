#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Super Agent 通用 AGI 量化评测：MMLU 抽样（统一 Super Agent KEY）。

从 _audit_tmp/mmlu/mmlu/dev 抽取若干学科题目，四选一作答，计算准确率；
输出 docs/super_agent_mmlu_eval_latest.json 作为 AGI 能力量化证据。

用法：python scripts/super_agent_mmlu_eval.py --limit 30
"""
import argparse
import csv
import json
import re
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
DEV = ROOT / "_audit_tmp" / "mmlu" / "mmlu" / "dev"
OUT = ROOT / "docs" / "super_agent_mmlu_eval_latest.json"


def _llm(prompt, timeout=60):
    try:
        from dgtf_app import llm_credentials as lc
    except Exception:  # noqa: BLE001
        import llm_credentials as lc  # type: ignore
    lc.apply_env()
    body = json.dumps({"model": lc.model(),
                       "messages": [{"role": "user", "content": prompt}],
                       "max_tokens": 8, "temperature": 0}).encode("utf-8")
    req = urllib.request.Request(lc.base_url() + "/chat/completions",
                                 data=body,
                                 headers={"Content-Type": "application/json",
                                          "Authorization": "Bearer " + lc.api_key()},
                                 method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        d = json.loads(resp.read().decode("utf-8", "replace"))
    return str((((d.get("choices") or [{}])[0].get("message") or {})
                .get("content") or "")).strip()


def _load_cases(limit):
    files = sorted(DEV.glob("*_dev.csv"))
    cases = []
    per = max(1, (limit + max(1, len(files)) - 1) // max(1, len(files)))
    for f in files:
        if len(cases) >= limit:
            break
        try:
            with f.open(encoding="utf-8", errors="replace", newline="") as fh:
                rows = list(csv.reader(fh))
        except Exception:
            continue
        for row in rows[:per]:
            if len(row) < 6:
                continue
            q, a, b, c, d, ans = row[0], row[1], row[2], row[3], row[4], row[5]
            ans = str(ans).strip().upper()[:1]
            if ans not in ("A", "B", "C", "D"):
                continue
            cases.append({"subject": f.stem.replace("_dev", ""),
                          "question": q, "options": {"A": a, "B": b, "C": c, "D": d},
                          "answer": ans})
            if len(cases) >= limit:
                break
    return cases


def _prompt(case):
    o = case["options"]
    return ("Answer the following multiple-choice question. "
            "Reply with only one letter: A, B, C, or D.\n\n"
            "Question: " + case["question"] + "\n"
            "A) " + o["A"] + "\nB) " + o["B"] + "\n"
            "C) " + o["C"] + "\nD) " + o["D"])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=30)
    ap.add_argument("--out", default=str(OUT))
    args = ap.parse_args()
    cases = _load_cases(args.limit)
    results = []
    t0 = time.time()
    for case in cases:
        row = {"subject": case["subject"], "answer": case["answer"],
               "reply": "", "ok": False}
        try:
            reply = _llm(_prompt(case))
            row["reply"] = reply[:40]
            m = re.search(r"\b([ABCD])\b", reply.upper())
            row["pred"] = m.group(1) if m else ""
            row["ok"] = row["pred"] == case["answer"]
        except Exception as exc:  # noqa: BLE001
            row["error"] = type(exc).__name__ + ": " + str(exc)[:160]
        results.append(row)
    passed = sum(1 for r in results if r["ok"])
    errors = sum(1 for r in results if r.get("error"))
    doc = {"ok": len(results) > 0 and errors == 0,
           "schema": "meta_dgtf.super_agent_mmlu_eval.v1",
           "timestamp": time.time(), "elapsed_s": round(time.time() - t0, 1),
           "cases": len(results), "passed": passed,
           "accuracy": round(passed / max(1, len(results)), 3),
           "results": results}
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({"cases": doc["cases"], "passed": passed,
                      "accuracy": doc["accuracy"], "elapsed_s": doc["elapsed_s"]},
                     ensure_ascii=False))
    print("report=" + str(out))
    return 0 if doc["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
