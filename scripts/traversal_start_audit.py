# -*- coding: utf-8 -*-
"""零成本起点/依赖审计：descend 1 起、ascend 0 起、dialectic 入口；both/all 依赖是否被破坏。"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "dgtf_engine"))
from dgtf_v2.traversal_goal import start_order, POLICIES  # noqa: E402

ROUTE = ["0", "1", "both", "all"]


def _check(policy: str, entry: str = "ascend") -> dict:
    so = start_order(policy, ROUTE, entry)
    order = so["order"]
    risks = []
    if order and order[0] != so["start"]:
        risks.append("start_not_first")
    if "both" in order:
        for dep in ("0", "1"):
            if dep in order and order.index(dep) > order.index("both"):
                risks.append("both_before_%s" % dep)
    if "all" in order and "both" in order and order.index("both") > order.index("all"):
        risks.append("all_before_both")
    end = str((POLICIES.get(policy) or {}).get("end") or "")
    return {"policy": policy, "entry": entry, "start": so["start"],
            "end": end, "order": order, "risks": risks,
            "dependencies_ok": not risks}


def main() -> int:
    rows = [_check("ascend"), _check("descend"),
            _check("dialectic", "ascend"), _check("dialectic", "descend")]
    out = {"schema": "dgtf.traversal_start_audit.v0", "n": len(rows),
           "rows": rows,
           "ok": all(r["dependencies_ok"] for r in rows),
           "note": "只审起点/层依赖；不保证 1 先跑不依赖 0 的具体引擎实现"}
    p = ROOT / "docs" / "traversal_start_audit_latest.json"
    p.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=1))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

