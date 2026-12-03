# -*- coding: utf-8 -*-
"""Label normalization: case/hyphen/underscore/punctuation."""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SUBS = [
    {"answer": "Sauce-Labs-Bike-Light center (954.5,339)"},
    {"answer": "Sauce_Labs_Backpack center (399.5,339)"},
    {"answer": "Submit! (162.5,219.5)"},
]
CASES = [
    ("Sauce Labs Bike Light (954.5,339)", True),
    ("sauce-labs-bike-light (954.5,339)", True),
    ("Sauce Labs Backpack (399.5,339)", True),
    ("Submit (162.5,219.5)", True),
    ("Sauce Labs Backpack (954.5,339)", False),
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
                     "result_ok": r.get("ok"), "errors": r.get("errors")})
    passed = sum(1 for x in rows if x["ok"])
    out = {"schema": "dgtf.numeric_label_normalize.v1",
           "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "n": len(rows), "pass": passed,
           "elapsed_s": round(time.time() - t0, 1), "rows": rows}
    fp = ROOT / "docs" / "reports" / (
        "numeric_label_normalize_" + time.strftime("%Y%m%d_%H%M%S") + ".json")
    fp.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                  encoding="utf-8")
    print(json.dumps({"ok": True, "n": len(rows), "pass": passed,
                      "out": str(fp)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
