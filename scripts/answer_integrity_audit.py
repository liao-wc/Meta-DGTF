# -*- coding: utf-8 -*-
"""答案完整性审计：查模板泄漏与自相矛盾（基于盲评发现）。"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FILES = {"A": "A.md", "B": "B.md", "C": "C.md"}
MARKERS = ["===WEB-NEED===", "显化说明", "模板", "SQL", "python"]
CONTRADICTIONS = [
    ("元层 clean=True", "closure_gap"),
    ("4/4 达标", "缺口"),
    ("过程门 ✅", "失败"),
    ("所有行动", "行动清单为空"),
]


def main() -> int:
    rows = []
    for k, fn in FILES.items():
        p = ROOT / "docs" / "blind_policy_v1" / fn
        txt = p.read_text(encoding="utf-8", errors="replace")
        found = [m for m in MARKERS if m in txt]
        contra = [{"claim": a, "conflict": b,
                   "seen": (a in txt and b in txt)}
                  for a, b in CONTRADICTIONS]
        rows.append({"id": k, "file": fn, "chars": len(txt),
                     "template_markers": found,
                     "contradictions": [c for c in contra if c["seen"]],
                     "clean": (not found) and not any(c["seen"] for c in contra)})
    out = {"schema": "dgtf.answer_integrity_audit.v0", "n": len(rows),
           "rows": rows, "clean_n": sum(1 for r in rows if r["clean"]),
           "note": "启发式审计；不是语义评审"}
    p = ROOT / "docs" / "answer_integrity_audit_latest.json"
    p.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=1)[:4000])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

