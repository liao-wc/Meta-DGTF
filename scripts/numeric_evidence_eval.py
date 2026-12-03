# -*- coding: utf-8 -*-
"""Numeric evidence consistency unit checks."""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SUBS = [{"answer": "buttons.png Submit center (162.5, 219.5)"},
        {"answer": "buttons.png Cancel center (418.5, 219.5)"}]
CASES = [
    ("(162.5,219.5)", True),
    ("(999,999)", False),
    ("no coordinates here", True),
    ("(418.5, 219.5)", True),
]


def main():
    sys.path.insert(0, str(ROOT))
    from dgtf_engine.sa import agent_loop as al
    rows = []
    t0 = time.time()
    for answer, expect in CASES:
        r = al._numeric_evidence(answer, SUBS)
        rows.append({"answer": answer, "expect": expect,
                     "ok": bool(r.get("ok")) == expect,
                     "result_ok": r.get("ok"),
                     "count": r.get("count"), "missing": r.get("missing")})
    passed = sum(1 for x in rows if x["ok"])
    out = {"schema": "dgtf.numeric_evidence.v1",
           "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "n": len(rows), "pass": passed,
           "elapsed_s": round(time.time() - t0, 1), "rows": rows}
    fp = ROOT / "docs" / "reports" / (
        "numeric_evidence_" + time.strftime("%Y%m%d_%H%M%S") + ".json")
    fp.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                  encoding="utf-8")
    print(json.dumps({"ok": True, "n": len(rows), "pass": passed,
                      "out": str(fp)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
