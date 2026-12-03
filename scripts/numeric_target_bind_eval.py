# -*- coding: utf-8 -*-
"""Coordinate-to-target binding unit checks."""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SUBS = [{"answer": "buttons.png Submit center (162.5, 219.5)"},
        {"answer": "buttons.png Cancel center (418.5, 219.5)"}]
CASES = [
    ("Submit (162.5,219.5); Cancel (418.5,219.5)", True),
    ("Submit (418.5,219.5); Cancel (162.5,219.5)", False),
    ("Submit (162.5,219.5)", True),
    ("Delete (1,2)", False),
    ("提交 (162.5,219.5)", False),
    ("Submit 的中心是 (162.5,219.5)", True),
    ("Cancel 坐标为 (418.5,219.5)", True),
    ("Submit is at (162.5,219.5)", True),
]


def main():
    sys.path.insert(0, str(ROOT))
    from dgtf_super_agent.src import agent_loop as al
    rows = []
    t0 = time.time()
    for answer, expect in CASES:
        r = al._numeric_target_bind(answer, SUBS)
        rows.append({"answer": answer, "expect": expect,
                     "ok": bool(r.get("ok")) == expect,
                     "result_ok": r.get("ok"), "errors": r.get("errors")})
    passed = sum(1 for x in rows if x["ok"])
    out = {"schema": "dgtf.numeric_target_bind.v1",
           "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "n": len(rows), "pass": passed,
           "elapsed_s": round(time.time() - t0, 1), "rows": rows}
    fp = ROOT / "docs" / "reports" / (
        "numeric_target_bind_" + time.strftime("%Y%m%d_%H%M%S") + ".json")
    fp.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                  encoding="utf-8")
    print(json.dumps({"ok": True, "n": len(rows), "pass": passed,
                      "out": str(fp)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
