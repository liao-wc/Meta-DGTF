# -*- coding: utf-8 -*-
"""零成本 policy 建议路由审计：按题面建议 policy，估算层子集与潜在成本。"""
from __future__ import annotations

import glob
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "dgtf_engine"))
from dgtf_v2.traversal_goal import select_policy  # noqa: E402

# 真实同题成本参考（tokens）
COST = {"descend": 81002, "ascend": 86830, "dialectic": 216906}
LAYERS = {"descend": ["1", "0"], "ascend": ["0", "1"],
          "dialectic": ["0", "1", "both", "all"]}


def main() -> int:
    fs = sorted(glob.glob(str(ROOT / "outputs" / "*.packed.json")),
                key=lambda p: Path(p).stat().st_mtime, reverse=True)[:20]
    rows = []
    counts = {"descend": 0, "ascend": 0, "dialectic": 0}
    for f in fs:
        d = json.loads(Path(f).read_text(encoding="utf-8", errors="replace"))
        q = str(d.get("question") or "")
        sel = select_policy(q)
        pol = sel.get("policy") or "ascend"
        counts[pol] = counts.get(pol, 0) + 1
        rows.append({"pack": Path(f).name, "policy": pol, "why": sel.get("why"),
                     "suggested_layers": LAYERS[pol],
                     "cost_ref": COST[pol],
                     "actual_route": [str(x) for x in (d.get("route") or [])]})
    base_all = COST["dialectic"]
    est = sum(COST[r["policy"]] for r in rows)
    out = {"schema": "dgtf.traversal_policy_route_audit.v0", "n": len(rows),
           "counts": counts, "rows": rows,
           "cost_if_all_dialectic": base_all * len(rows),
           "cost_if_suggested": est,
           "estimated_saving_ratio": round(1 - est / (base_all * len(rows)), 3) if rows else 0,
           "note": "成本参考来自同题真跑；不是质量保证；建议未执行"}
    p = ROOT / "docs" / "traversal_policy_route_audit_latest.json"
    p.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({"n": out["n"], "counts": counts,
                      "cost_if_all_dialectic": out["cost_if_all_dialectic"],
                      "cost_if_suggested": out["cost_if_suggested"],
                      "estimated_saving_ratio": out["estimated_saving_ratio"]},
                     ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

