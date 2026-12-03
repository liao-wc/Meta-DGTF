# -*- coding: utf-8 -*-
"""Far-label bbox binding unit checks (paragraph style)."""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SUBS = [
    {"answer": "buttons.png 中定位到 “Submit”\n- bbox: x=116.0, y=208.0, width=93.0, height=23.0"},
    {"answer": "buttons.png 中定位到 “Cancel”\n- bbox: x=376.0, y=208.0, width=85.0, height=23.0"},
]
CASES = [
    ("定位到 “Submit”\nbbox: x=116,y=208,width=93,height=23", True),
    ("定位到 “Submit”\nbbox: x=376,y=208,width=85,height=23", False),
    ("定位到 “Cancel”\nbbox: x=376,y=208,width=85,height=23", True),
    ("定位到 “Delete”\nbbox: x=1,y=2,width=3,height=4", False),
    ("没有 bbox", True),
]


def main():
    sys.path.insert(0, str(ROOT))
    from dgtf_engine.sa import agent_loop as al
    rows = []
    t0 = time.time()
    for answer, expect in CASES:
        r = al._far_bbox_target_bind(answer, SUBS)
        rows.append({"answer": answer, "expect": expect,
                     "ok": bool(r.get("ok")) == expect,
                     "result_ok": r.get("ok"), "errors": r.get("errors"),
                     "final_map": r.get("final_map")})
    passed = sum(1 for x in rows if x["ok"])
    out = {"schema": "dgtf.far_bbox_target.v1",
           "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "n": len(rows), "pass": passed,
           "elapsed_s": round(time.time() - t0, 1), "rows": rows}
    fp = ROOT / "docs" / "reports" / (
        "far_bbox_target_" + time.strftime("%Y%m%d_%H%M%S") + ".json")
    fp.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                  encoding="utf-8")
    print(json.dumps({"ok": True, "n": len(rows), "pass": passed,
                      "out": str(fp)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
