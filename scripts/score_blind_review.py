# -*- coding: utf-8 -*-
"""汇总外部盲评分数（无分数时 pending）。"""
from __future__ import annotations
import argparse, csv, json
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
D = ROOT / "docs" / "blind_review_v1"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--scores", default=str(D / "scores.csv"))
    ap.add_argument("--json", default=str(D / "scores_summary.json"))
    args = ap.parse_args()
    p = Path(args.scores)
    if not p.is_file():
        print(json.dumps({"status": "pending", "reason": "no scores.csv",
                          "template": str(D / "scores_template.csv")},
                         ensure_ascii=False, indent=1))
        return 0
    rows = []
    with p.open("r", encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            vals = []
            for k in ("relevance", "evidence", "ambiguity", "tension", "risk", "overall"):
                v = str(r.get(k) or "").strip()
                try:
                    x = int(float(v))
                    if 1 <= x <= 5:
                        vals.append(x)
                except Exception:
                    pass
            if vals:
                rows.append({"review_id": r.get("review_id"),
                             "mean": round(sum(vals) / len(vals), 3),
                             "n_fields": len(vals), "comments": r.get("comments") or ""})
    out = {"schema": "dgtf.blind_review.scores.v1", "n": len(rows),
           "mean": round(sum(x["mean"] for x in rows) / len(rows), 3) if rows else None,
           "rows": rows}
    Path(args.json).write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=1)[:2000])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

