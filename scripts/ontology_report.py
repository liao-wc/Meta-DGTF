# -*- coding: utf-8 -*-
"""DGTF 本体报告 CLI（零云）：把最近产物翻译成符号读数。"""
from __future__ import annotations

import argparse
import glob
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "dgtf_engine"))
sys.path.insert(0, str(ROOT / "dgtf_engine" / "dgtf_v2"))

from dgtf_v2.charter import load as charter_load  # noqa: E402
from dgtf_v2.ontology import build_report  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--latest", type=int, default=5)
    ap.add_argument("--json", default="docs/ontology/latest.json")
    a = ap.parse_args()
    fs = sorted(glob.glob(str(ROOT / "outputs" / "*.packed.json")),
                key=lambda p: Path(p).stat().st_mtime, reverse=True)[:max(1, a.latest)]
    rows = []
    for f in fs:
        try:
            d = json.loads(Path(f).read_text(encoding="utf-8", errors="replace"))
        except Exception:
            continue
        r = build_report(d)
        r["pack"] = Path(f).name
        rows.append(r)
    out = {"schema": "dgtf.ontology.batch.v0.1", "charter": charter_load(),
           "n": len(rows), "rows": rows}
    p = ROOT / a.json
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({"n": len(rows),
                      "traversal": [r["traversal"]["policy"] for r in rows],
                      "zero_categories": [r["zero"]["categories"] for r in rows],
                      "tension_unresolved": [r["tension"]["unresolved_kept"] for r in rows],
                      "integration_modes": [r["integration"]["mode"] for r in rows],
                      "warnings_n": [len(r["audit"]["warnings"]) for r in rows]},
                     ensure_ascii=False, indent=1)[:3000])
    print("out ->", p)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

