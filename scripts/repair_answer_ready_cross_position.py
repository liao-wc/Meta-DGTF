# -*- coding: utf-8 -*-
"""Repair legacy cross-position answer_ready flags when decision_trace is authoritative."""
from __future__ import annotations

import argparse
import glob
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--latest", type=int, default=1)
    a = ap.parse_args()
    fs = sorted((ROOT / "outputs").glob("*.packed.json"),
                key=lambda p: p.stat().st_mtime, reverse=True)[:max(1, a.latest)]
    changed = 0
    for f in fs:
        d = json.loads(f.read_text(encoding="utf-8", errors="replace"))
        dt = d.get("decision_trace") or {}
        q = d.get("quality") or {}
        if (bool(dt.get("answer_ready")) and str(dt.get("answer_quality")) == "verified"
                and (not q.get("answer_ready") or str(q.get("answer_quality")) != "verified")):
            q["answer_ready"] = True
            q["answer_quality"] = "verified"
            q["answer_ready_reason"] = str(dt.get("answer_ready_reason") or
                                           "非事实题：四层过程合同全达标且答案非空")
            d["quality"] = q
            changed += 1
            if a.write:
                f.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
            print("SYNC", f.name, q.get("answer_ready"), q.get("answer_quality"))
    print("changed", changed)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
