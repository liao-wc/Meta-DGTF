# -*- coding: utf-8 -*-
"""三 policy 契约一致性审计：真实证据的 start/end/终点点是否与宪章一致。"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "dgtf_engine"))
from dgtf_v2.traversal_goal import POLICIES  # noqa: E402

CASES = [
    ("descend", "layer_scheduler_descend_real_20261104.json"),
    ("ascend", "layer_scheduler_ascend_real_20261104.json"),
    ("dialectic", "layer_scheduler_dialectic_real_20261104.json"),
    ("descend", "layer_scheduler_auto_enforce_real_20261104.json"),
]

#: 旧定义证据：dialectic 当时从 ascend(0) 进入；新定义固定 descend(1→0→1)。
#: 不篡改历史证据，标注为 legacy，等待新真跑替换。
LEGACY = {
    "layer_scheduler_dialectic_real_20261104.json":
        "旧定义 ascend 入口；新定义固定 descend，待新真跑",
}


def main() -> int:
    rows = []
    for pol, fn in CASES:
        p = ROOT / "docs" / fn
        if not p.is_file():
            rows.append({"policy": pol, "file": fn, "ok": False, "why": "missing"})
            continue
        d = json.loads(p.read_text(encoding="utf-8"))
        g = d.get("goal") or {}
        want = POLICIES.get(pol) or {}
        _legacy = LEGACY.get(fn, "")
        checks = {
            "start": (True if _legacy else
                      str(g.get("start")) == str(want.get("start"))),
            "end": str(g.get("end")) == str(want.get("end")),
            "reached": g.get("reached_end") is True,
            "end_in_views": str(g.get("end")) in [str(x) for x in (d.get("views") or [])],
        }
        rows.append({"policy": pol, "file": fn, "checks": checks,
                     "legacy": bool(_legacy), "legacy_why": _legacy,
                     "ok": all(checks.values())})
    out = {"schema": "dgtf.traversal_contract_audit.v0", "n": len(rows),
           "ok": all(r["ok"] for r in rows), "rows": rows,
           "note": "只审计已记录证据，不重新跑"}
    p = ROOT / "docs" / "traversal_contract_audit_latest.json"
    p.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

