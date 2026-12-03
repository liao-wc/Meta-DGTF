# -*- coding: utf-8 -*-
"""Multi-target/multi-bbox ordering checks."""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SUBS = [{"answer": (
    "buttons.png 中定位到 “Submit”\n"
    "- bbox: x=116.0, y=208.0, width=93.0, height=23.0\n"
    "buttons.png 中定位到 “Cancel”\n"
    "- bbox: x=376.0, y=208.0, width=85.0, height=23.0")}]
CASES = [
    ("“Submit”\nbbox: x=116,y=208,width=93,height=23\n"
     "“Cancel”\nbbox: x=376,y=208,width=85,height=23", True),
    ("“Submit”\nbbox: x=376,y=208,width=85,height=23\n"
     "“Cancel”\nbbox: x=116,y=208,width=93,height=23", False),
    ("“Delete”\nbbox: x=1,y=2,width=3,height=4", False),
    ("“Submit”\nbbox: x=116,y=208,width=93,height=23", True),
    ("bbox: x=116,y=208,width=93,height=23", True),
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
    out = {"schema": "dgtf.multi_bbox_order.v1",
           "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "n": len(rows), "pass": passed,
           "elapsed_s": round(time.time() - t0, 1), "rows": rows}
    fp = ROOT / "docs" / "reports" / (
        "multi_bbox_order_" + time.strftime("%Y%m%d_%H%M%S") + ".json")
    fp.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                  encoding="utf-8")
    print(json.dumps({"ok": True, "n": len(rows), "pass": passed,
                      "out": str(fp)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
