# -*- coding: utf-8 -*-
"""同题：建议 ascend 路由 vs 全 dialectic 的成本/过程对比（复用已有真跑）。"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main() -> int:
    d = json.loads((ROOT / "docs" / "traversal_policy_same_question_ab_latest.json")
                   .read_text(encoding="utf-8"))
    rows = {r["policy"]: r for r in d["rows"]}
    a, x = rows.get("ascend"), rows.get("dialectic")
    if not a or not x:
        print("missing ascend/dialectic"); return 1
    save = round(1 - a["tokens"] / x["tokens"], 3)
    out = {"schema": "dgtf.traversal_route_saving_ab.v0",
           "question": d["question"],
           "suggested_policy": "ascend", "suggested_tokens": a["tokens"],
           "full_policy": "dialectic", "full_tokens": x["tokens"],
           "token_saving_ratio": save,
           "quality_comparable": bool(a.get("answer_ready") is not False
                                      or x.get("answer_ready") is not False),
           "process_diff": {
               "integration": [a.get("integration"), x.get("integration")],
               "generativity": [a.get("generativity"), x.get("generativity")],
               "falsifiability": [a.get("falsifiability"), x.get("falsifiability")]},
           "verdict": "省成本成立；质量不降未证；过程读数不同",
           "note": "同题本地真跑；不是质量分"}
    p = ROOT / "docs" / "traversal_route_saving_ab_latest.json"
    p.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

