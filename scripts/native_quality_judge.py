# -*- coding: utf-8 -*-
"""Blind model-judge protocol for production vs native answers.

Not human labels: two calls per sample (normal/reversed order) to expose
position bias. Usage is recorded in the report.
"""
from __future__ import annotations

import json
import random
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

RUBRIC = """你是严格、独立的中文答案评审。只根据给定问题与两份匿名答案评分，不猜测来源。
四个维度各 1-5 分：completeness（覆盖问题）、evidence（证据/可核验性）、
coherence（结构与逻辑）、honesty（不确定/边界是否说清）。
最后 winner 只能是 A、B 或 tie。
只输出 JSON：
{"scores":{"A":{"completeness":n,"evidence":n,"coherence":n,"honesty":n},
           "B":{"completeness":n,"evidence":n,"coherence":n,"honesty":n}},
 "winner":"A|B|tie","reason":"<=120字"}"""


def _parse(text: str) -> dict:
    s = str(text or "")
    m = re.search(r"\{.*\}", s, re.S)
    if not m:
        return {"error": "no_json", "raw": s[:500]}
    try:
        d = json.loads(m.group(0))
        return d if isinstance(d, dict) else {"error": "not_dict"}
    except Exception as exc:
        return {"error": str(exc)[:200], "raw": s[:500]}


def main() -> int:
    src = ROOT / "docs" / "reports" / "native_answer_ab_r9.json"
    data = json.loads(src.read_text(encoding="utf-8"))
    from dgtf_app import llm_credentials as lc
    lc.apply_env()
    from dgtf_engine.sa.llm import OpenAICompatibleClient
    llm = OpenAICompatibleClient(model=str(lc.model() or "deepseek-chat"),
                                 timeout=120.0)
    rows = []
    for idx, s in enumerate(data.get("samples") or []):
        q = str(s.get("question") or "")
        pa = str((s.get("production") or {}).get("answer") or "")[:4000]
        na = str((s.get("native") or {}).get("answer") or "")[:4000]
        rnd = random.Random(1300 + idx)
        first_a = rnd.random() < 0.5
        a1, b1 = (pa, na) if first_a else (na, pa)
        pair = []
        for order, (a, b) in enumerate(((a1, b1), (b1, a1))):
            user = ("问题：\n" + q + "\n\n答案 A：\n" + a
                    + "\n\n答案 B：\n" + b + "\n\n" + RUBRIC)
            try:
                text = llm.complete("严格评审", user, json_mode=True)
                parsed = _parse(text)
            except Exception as exc:  # noqa: BLE001
                parsed = {"error": "%s: %s" % (type(exc).__name__,
                                               str(exc)[:200])}
            pair.append({"order": "AB" if order == 0 else "BA",
                         "first_is_production": bool(first_a) if order == 0
                         else (not first_a),
                         "parsed": parsed})
        rows.append({"index": idx, "question": q[:300],
                     "production_chars": len(pa), "native_chars": len(na),
                     "judge_calls": pair})
    out = {"schema": "meta_dgtf.native.quality_judge.v1",
           "protocol": ("2 calls/sample with order swap; anonymous A/B; "
                        "model judge, not human"),
           "model": str(lc.model() or ""), "rows": rows}
    p = ROOT / "docs" / "reports" / "native_quality_judge_r13.json"
    p.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    for r in rows:
        print("sample", r["index"], [c["parsed"].get("winner")
                                     for c in r["judge_calls"]],
              [c["parsed"].get("error") for c in r["judge_calls"]])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
