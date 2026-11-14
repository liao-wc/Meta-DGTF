#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Audit answer_gates ordering defect: gates say empty while answer exists."""
import json
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "answer_gates_ordering_latest.json"


def main():
    rows = []
    total = 0
    for p in sorted((ROOT / "outputs").glob("*.packed.json")):
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            continue
        if "result" in d:
            continue
        total += 1
        q = d.get("quality") or {}
        s = q.get("answer_summary") or d.get("answer_summary") or {}
        gates = q.get("answer_gates") or {}
        rel = (gates.get("relevance") or {}).get("verdict")
        ans = str(s.get("answer") or "").strip()
        off = list(s.get("official_evidence_ids") or [])
        if rel == "empty" and ans:
            rows.append({"file": p.name, "id": d.get("id"),
                         "answer_chars": len(ans),
                         "official_evidence_ids": off,
                         "answer_quality": q.get("answer_quality"),
                         "answer_ready": q.get("answer_ready"),
                         "gate_reason": (gates.get("relevance") or {}).get("reason")})
    doc = {"schema": "dgtf.answer_gates_ordering_audit.v1",
           "ts": time.time(), "scanned": total,
           "suspects": len(rows), "rows": rows[:100],
           "verdict": ("ordering_defect_present" if rows else "clean")}
    OUT.write_text(json.dumps(doc, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print(json.dumps({"scanned": total, "suspects": len(rows),
                      "verdict": doc["verdict"]}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
