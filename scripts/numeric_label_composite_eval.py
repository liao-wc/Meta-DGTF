# -*- coding: utf-8 -*-
"""Composite label coordinate binding checks."""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SUBS = [
    {"answer": "buttons.png Sauce Labs Bike Light center (954.5, 339)"},
    {"answer": "buttons.png Sauce Labs Backpack center (399.5, 339)"},
    {"answer": "Product Button A (10,20)"},
]
CASES = [
    ("Sauce Labs Bike Light (954.5,339)", True),
    ("Sauce Labs Bike Light (399.5,339)", False),
    ("Sauce Labs Backpack (399.5,339)", True),
    ("Product Button A (10,20)", True),
    ("Product Button B (10,20)", False),
]


def main():
    sys.path.insert(0, str(ROOT))
    from dgtf_engine.sa import agent_loop as al
    rows = []
    t0 = time.time()
    for answer, expect in CASES:
        r = al._numeric_target_bind(answer, SUBS)
        rows.append({"answer": answer, "expect": expect,
                     "ok": bool(r.get("ok")) == expect,
                     "result_ok": r.get("ok"), "errors": r.get("errors"),
                     "final_map": r.get("final_map")})
    passed = sum(1 for x in rows if x["ok"])
    out = {"schema": "dgtf.numeric_label_composite.v1",
           "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "n": len(rows), "pass": passed,
           "elapsed_s": round(time.time() - t0, 1), "rows": rows}
    fp = ROOT / "docs" / "reports" / (
        "numeric_label_composite_" + time.strftime("%Y%m%d_%H%M%S") + ".json")
    fp.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                  encoding="utf-8")
    print(json.dumps({"ok": True, "n": len(rows), "pass": passed,
                      "out": str(fp)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
