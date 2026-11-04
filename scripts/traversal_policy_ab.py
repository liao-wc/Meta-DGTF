# -*- coding: utf-8 -*-
"""三 policy 真实 pack 的过程读数对比（非同题质量 A/B）。"""
from __future__ import annotations

import glob
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "dgtf_engine"))
from dgtf_v2.ontology import build_report  # noqa: E402

CASES = {
    "descend": ("layer_scheduler_descend_real_20261104.json", "ls_descend_artifacts"),
    "ascend": ("layer_scheduler_ascend_real_20261104.json", "ls_ascend_artifacts"),
    "dialectic": ("layer_scheduler_dialectic_real_20261104.json", "ls_dialectic_artifacts"),
}


def main() -> int:
    rows = []
    for pol, (meta, d) in CASES.items():
        md = json.loads((ROOT / "docs" / meta).read_text(encoding="utf-8"))
        packs = sorted((ROOT / "_audit_tmp" / d).glob("*.packed.json"),
                       key=lambda p: p.stat().st_mtime)
        pack = json.loads(packs[-1].read_text(encoding="utf-8", errors="replace"))
        rep = build_report(pack)
        rows.append({
            "policy": pol, "question": md.get("question"),
            "goal": md.get("goal"), "views": md.get("views"),
            "tokens": md.get("tokens"), "calls": md.get("calls"),
            "zero": (rep.get("zero") or {}).get("categories") or [],
            "tension_kept": (rep.get("tension") or {}).get("unresolved_kept"),
            "integration": (rep.get("integration") or {}).get("mode"),
            "generativity": rep.get("generativity"),
            "falsifiability": (rep.get("falsifiability") or {}).get("has_reversal_conditions"),
        })
    out = {"schema": "dgtf.traversal_policy_ab.v0", "n": len(rows), "rows": rows,
           "note": "不同问题上的过程读数对比；不是同题质量 A/B，不能证明优劣"}
    p = ROOT / "docs" / "traversal_policy_ab_latest.json"
    p.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=1)[:5000])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

