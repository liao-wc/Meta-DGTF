# -*- coding: utf-8 -*-
"""Claims Ledger 审计：状态合法、证据路径存在、无无证据的 validated。零云。"""
from __future__ import annotations
import argparse, json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LEDGER = ROOT / "docs" / "claims_ledger.md"
ALLOWED = {"mechanism", "validated", "partial", "speculative", "metaphor", "refuted"}
PATH_RE = re.compile(r"((?:docs|scripts|dgtf_engine|benchmarks)/[\w\u4e00-\u9fff./_-]+\.(?:jsonl|json|md|py)(?![A-Za-z]))")


def audit() -> dict:
    rows = []
    counts = {}
    missing = []
    for line in LEDGER.read_text(encoding="utf-8", errors="replace").splitlines():
        if not line.strip().startswith("| C"):
            continue
        parts = [x.strip() for x in line.strip().strip("|").split("|")]
        if len(parts) < 5:
            continue
        cid, claim, op, evidence, status = parts[:5]
        status = status.split()[0].strip("*").strip()
        _m = re.match(r"[a-zA-Z]+", status)
        status = _m.group(0).lower() if _m else status
        counts[status] = counts.get(status, 0) + 1
        paths = PATH_RE.findall(evidence)
        exists = [p for p in paths if (ROOT / p).is_file()]
        miss = [p for p in paths if not (ROOT / p).is_file()]
        if miss:
            missing.extend({"id": cid, "missing": miss})
        ok = status in ALLOWED
        if status == "validated" and not exists:
            ok = False
        rows.append({"id": cid, "status": status, "paths": paths,
                     "exists": len(exists), "missing": miss, "ok": ok})
    bad = [r for r in rows if not r["ok"]]
    return {"schema": "dgtf.claims_audit.v1", "n": len(rows),
            "counts": counts, "missing": missing,
            "bad": [{"id": r["id"], "status": r["status"]} for r in bad],
            "speculative": counts.get("speculative", 0),
            "ok": (not missing and not bad and counts.get("speculative", 0) > 0),
            "rows": rows}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default="")
    args = ap.parse_args()
    d = audit()
    print(json.dumps({k: d[k] for k in ("n", "counts", "missing", "bad",
                                        "speculative", "ok")},
                     ensure_ascii=False, indent=1))
    if args.json:
        p = ROOT / args.json
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
        print("out ->", p)
    return 0 if d["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

