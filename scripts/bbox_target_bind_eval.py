# -*- coding: utf-8 -*-
"""BBox-to-target binding unit checks."""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SUBS = [
    {"answer": "Submit bbox: x=116, y=208, width=93, height=23"},
    {"answer": "Cancel bbox (376,208,85,23)"},
]
CASES = [
    ("Submit bbox (116,208,93,23)", True),
    ("Submit bbox (376,208,85,23)", False),
    ("Cancel bbox (376,208,85,23)", True),
    ("Delete bbox (1,2,3,4)", False),
    ("no bbox here", True),
]


def main():
    sys.path.insert(0, str(ROOT))
    from dgtf_engine.sa import agent_loop as al
    rows = []
    t0 = time.time()
    for answer, expect in CASES:
        r = al._bbox_target_bind(answer, SUBS)
        rows.append({"answer": answer, "expect": expect,
                     "ok": bool(r.get("ok")) == expect,
                     "result_ok": r.get("ok"), "errors": r.get("errors"),
                     "final_map": r.get("final_map")})
    passed = sum(1 for x in rows if x["ok"])
    out = {"schema": "dgtf.bbox_target_bind.v1",
           "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "n": len(rows), "pass": passed,
           "elapsed_s": round(time.time() - t0, 1), "rows": rows}
    fp = ROOT / "docs" / "reports" / (
        "bbox_target_bind_" + time.strftime("%Y%m%d_%H%M%S") + ".json")
    fp.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                  encoding="utf-8")
    print(json.dumps({"ok": True, "n": len(rows), "pass": passed,
                      "out": str(fp)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
