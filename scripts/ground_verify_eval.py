# -*- coding: utf-8 -*-
"""Grounding crop self-verification with local VLM."""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
IMG = ROOT / "dgtf_memory" / "evals" / "vision_tasks" / "buttons.png"
CASES = [
    ("submit_bbox", {"x": 116, "y": 208, "width": 93, "height": 23},
     "Submit", True),
    ("empty_bbox", {"x": 0, "y": 0, "width": 20, "height": 20},
     "Submit", False),
    ("cancel_bbox", {"x": 376, "y": 208, "width": 85, "height": 23},
     "Cancel", True),
    ("oob_bbox", {"x": 9999, "y": 9999, "width": 10, "height": 10},
     "Submit", False),
]


def main():
    sys.path.insert(0, str(ROOT))
    from dgtf_engine.sa import vision
    rows = []
    t0 = time.time()
    for name, bbox, target, expect in CASES:
        got = vision._verify_ground_crop(str(IMG), target, bbox)
        rows.append({"case": name, "ok": bool(got) == expect,
                     "expect": expect, "got": bool(got)})
    passed = sum(1 for x in rows if x["ok"])
    out = {"schema": "dgtf.ground_verify.v1",
           "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "n": len(rows), "pass": passed,
           "elapsed_s": round(time.time() - t0, 1), "rows": rows}
    fp = ROOT / "docs" / "reports" / (
        "ground_verify_" + time.strftime("%Y%m%d_%H%M%S") + ".json")
    fp.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                  encoding="utf-8")
    print(json.dumps({"ok": True, "n": len(rows), "pass": passed,
                      "out": str(fp)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
