# -*- coding: utf-8 -*-
"""可证伪研究议程校验（零云）：只校验结构，不声称结论。"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "artifacts" / "research" / "agenda_v0.json"
REQ = ("id", "question", "working_hypothesis", "observable", "prediction",
       "falsifier", "minimal_experiment", "status")


def check() -> dict:
    d = json.loads(SRC.read_text(encoding="utf-8"))
    lines = d.get("lines") or []
    bad = []
    for r in lines:
        miss = [k for k in REQ if not str(r.get(k) or "").strip()]
        if miss:
            bad.append({"id": r.get("id"), "missing": miss})
    ids = [r.get("id") for r in lines]
    if len(ids) != len(set(ids)):
        bad.append({"id": None, "missing": ["duplicate ids"]})
    return {"schema": d.get("schema"), "n": len(lines),
            "all_not_started": all(r.get("status") == "not_started" for r in lines),
            "bad": bad, "ok": not bad,
            "note": "结构可证伪 ≠ 已有实证结论；四条线全部 not_started"}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default="docs/research/agenda_latest.json")
    a = ap.parse_args()
    r = check()
    p = ROOT / a.json
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(r, ensure_ascii=False, indent=1))
    return 0 if r["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

