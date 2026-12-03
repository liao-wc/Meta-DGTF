# -*- coding: utf-8 -*-
"""Grounding crop verification tolerance/false-accept checks."""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
IMG = ROOT / "dgtf_memory" / "evals" / "vision_tasks" / "buttons.png"
CASES = [
    ("correct_submit", {"x": 116, "y": 208, "width": 93, "height": 23},
     "Submit", True),
    ("cancel_bbox_as_submit",
     {"x": 376, "y": 208, "width": 85, "height": 23}, "Submit", False),
    ("shifted_40px", {"x": 156, "y": 208, "width": 93, "height": 23},
     "Submit", True),
    ("empty_region", {"x": 0, "y": 0, "width": 20, "height": 20},
     "Submit", False),
    ("expanded", {"x": 100, "y": 190, "width": 130, "height": 60},
     "Submit", True),
]


def main():
    sys.path.insert(0, str(ROOT))
    from dgtf_engine.sa import vision
    rows = []
    t0 = time.time()
    for name, bbox, target, expect in CASES:
        got = bool(vision._verify_ground_crop(str(IMG), target, bbox))
        rows.append({"case": name, "ok": got == expect,
                     "expect": expect, "got": got})
    passed = sum(1 for x in rows if x["ok"])
    out = {"schema": "dgtf.ground_verify_tolerance.v1",
           "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "n": len(rows), "pass": passed,
           "elapsed_s": round(time.time() - t0, 1), "rows": rows}
    fp = ROOT / "docs" / "reports" / (
        "ground_verify_tolerance_" + time.strftime("%Y%m%d_%H%M%S") + ".json")
    fp.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                  encoding="utf-8")
    print(json.dumps({"ok": True, "n": len(rows), "pass": passed,
                      "out": str(fp)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
