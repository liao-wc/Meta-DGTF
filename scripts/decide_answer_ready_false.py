# -*- coding: utf-8 -*-
"""P3: 353 条 answer_ready=false 的逐类处置决定（不改历史状态）。"""
from __future__ import annotations
import json
from collections import Counter
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REVIEW = ROOT / "docs" / "answer_ready_false_review_latest.json"
OUT = ROOT / "docs" / "answer_ready_false_decisions_latest.json"
DECISION = {
    "contract_missing": "keep_unverified__future_contract_gate",
    "no_reason": "annotate_missing_reason__no_rerun",
    "external_unverified": "external_review_queue__no_status_flip",
    "empty_answer": "historical_keep_unverified__no_auto_rewrite",
    "process_unverified": "keep_unverified__future_process_gate",
    "budget_truncated": "accepted_truncated__no_rerun",
    "answer_shape": "keep_unverified__future_answer_quality",
    "evidence_layers": "keep_unverified__future_evidence_gate",
}


def build() -> dict:
    d = json.loads(REVIEW.read_text(encoding="utf-8"))
    rows = d.get("records") or []
    out_rows = []
    by = Counter()
    for x in rows:
        cat = str(x.get("category") or "other")
        decision = DECISION.get(cat, "keep_unverified__manual")
        by[cat] += 1
        out_rows.append({"run_id": x.get("run_id"), "file": x.get("file"),
                         "category": cat, "decision": decision,
                         "status_kept": "unverified", "rewritten": False})
    out = {"schema": "dgtf.answer_ready_false_decisions.v1",
           "generated_at": datetime.now().isoformat(timespec="seconds"),
           "total": len(out_rows),
           "decisions_by_category": [{"category": k, "n": v,
                                       "decision": DECISION.get(k, "keep_unverified__manual")}
                                      for k, v in by.most_common()],
           "policy": "全部保留 unverified；不批量翻真；历史错误不重跑；未来用对应 gate 防回归。",
           "records": out_rows}
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    return out


if __name__ == "__main__":
    o = build()
    print(json.dumps({"ok": True, "total": o["total"],
                      "categories": o["decisions_by_category"],
                      "report": str(OUT)}, ensure_ascii=False))
