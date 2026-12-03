# -*- coding: utf-8 -*-
"""One-target multiple bboxes set binding."""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SUBS = [{"answer": (
    "buttons.png 中定位到 “Submit”，有两个候选 bbox\n"
    "bbox: x=116,y=208,width=93,height=23\n"
    "bbox: x=0,y=0,width=10,height=10")}]
CASES = [
    ("“Submit”\nbbox: x=0,y=0,width=10,height=10\n"
     "bbox: x=116,y=208,width=93,height=23", True),
    ("“Submit”\nbbox: x=116,y=208,width=93,height=23\n"
     "bbox: x=0,y=0,width=10,height=10\n"
     "bbox: x=1,y=1,width=2,height=2", False),
    ("“Submit”\nbbox: x=116,y=208,width=93,height=23", False),
    ("“Delete”\nbbox: x=1,y=1,width=2,height=2", False),
    ("没有 bbox", True),
]


def main():
    sys.path.insert(0, str(ROOT))
    from dgtf_engine.sa import agent_loop as al
    rows = []
    t0 = time.time()
    for answer, expect in CASES:
        r = al._far_bbox_multi_bind(answer, SUBS)
        rows.append({"answer": answer, "expect": expect,
                     "ok": bool(r.get("ok")) == expect,
                     "result_ok": r.get("ok"), "errors": r.get("errors")})
    passed = sum(1 for x in rows if x["ok"])
    out = {"schema": "dgtf.one_target_multi_bbox.v1",
           "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "n": len(rows), "pass": passed,
           "elapsed_s": round(time.time() - t0, 1), "rows": rows}
    fp = ROOT / "docs" / "reports" / (
        "one_target_multi_bbox_" + time.strftime("%Y%m%d_%H%M%S") + ".json")
    fp.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                  encoding="utf-8")
    print(json.dumps({"ok": True, "n": len(rows), "pass": passed,
                      "out": str(fp)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
