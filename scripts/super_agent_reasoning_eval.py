#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""MMLU strategy eval: direct vs chain-of-thought, optional model override."""
import argparse
import json
import re
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import super_agent_mmlu_eval as m  # noqa: E402
from dgtf_app import llm_credentials as lc  # noqa: E402


def ask(prompt, model, max_tokens):
    body = json.dumps({"model": model,
                       "messages": [{"role": "user", "content": prompt}],
                       "max_tokens": max_tokens, "temperature": 0}).encode("utf-8")
    req = urllib.request.Request(
        lc.base_url() + "/chat/completions", data=body,
        headers={"Content-Type": "application/json",
                 "Authorization": "Bearer " + lc.api_key()},
        method="POST")
    with urllib.request.urlopen(req, timeout=180) as resp:
        d = json.loads(resp.read().decode("utf-8", "replace"))
    return str((((d.get("choices") or [{}])[0].get("message") or {})
                .get("content") or "")).strip()


def prompt_for(case, strategy):
    p = m._prompt(case)
    if strategy in ("cot", "sc3"):
        return (p + "\n\nThink step by step. Then output the final line "
                "exactly as: Answer: <A/B/C/D>")
    return p


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=100)
    ap.add_argument("--strategy", choices=["direct", "cot", "sc3"], default="cot")
    ap.add_argument("--model", default="")
    ap.add_argument("--max-tokens", type=int, default=0)
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    model = str(a.model or lc.model() or "deepseek-chat")
    max_tokens = int(a.max_tokens or (512 if a.strategy in ("cot", "sc3") else 8))
    cases = m._load_cases(a.limit)
    rows = []
    t0 = time.time()
    for c in cases:
        row = {"subject": c["subject"], "answer": c["answer"]}
        try:
            if a.strategy == "sc3":
                samples = []
                replies = []
                for _ in range(3):
                    txt = ask(prompt_for(c, "cot"), model, max_tokens)
                    replies.append(txt)
                    letters = re.findall(r"\b([ABCD])\b", txt.upper())
                    samples.append(letters[-1] if letters else "")
                counts = {}
                for s in samples:
                    if s:
                        counts[s] = counts.get(s, 0) + 1
                pred = (max(counts, key=counts.get) if counts else
                        (samples[0] if samples else ""))
                row.update({"pred": pred, "samples": samples,
                            "sample_agreement": (counts.get(pred, 0) / 3.0),
                            "ok": pred == c["answer"],
                            "reply": replies[0][-160:] if replies else ""})
            else:
                txt = ask(prompt_for(c, a.strategy), model, max_tokens)
                letters = re.findall(r"\b([ABCD])\b", txt.upper())
                pred = letters[-1] if letters else ""
                row.update({"pred": pred, "ok": pred == c["answer"],
                            "reply": txt[-160:]})
        except Exception as exc:  # noqa: BLE001
            row["error"] = type(exc).__name__ + ": " + str(exc)[:160]
        rows.append(row)
    passed = sum(1 for r in rows if r.get("ok"))
    out = {"schema": "dgtf.mmlu_strategy_eval.v1", "ts": time.time(),
           "model": model, "strategy": a.strategy,
           "max_tokens": max_tokens, "cases": len(rows),
           "passed": passed,
           "accuracy": round(passed / max(1, len(rows)), 3),
           "elapsed_s": round(time.time() - t0, 1), "results": rows}
    p = Path(a.out or (ROOT / "docs" /
                       ("super_agent_reasoning_%s_%s.json"
                        % (model.replace("/", "_"), a.strategy))))
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: out[k] for k in ("model", "strategy", "cases",
                                          "passed", "accuracy",
                                          "elapsed_s")},
                     ensure_ascii=False))
    print("report=" + str(p))
    return 0 if not any(r.get("error") for r in rows) else 1


if __name__ == "__main__":
    raise SystemExit(main())
