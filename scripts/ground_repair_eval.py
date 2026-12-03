# -*- coding: utf-8 -*-
"""Grounding verify-or-repair (expand bbox) checks."""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
IMG = ROOT / "dgtf_memory" / "evals" / "vision_tasks" / "buttons.png"
CASES = [
    ("correct", {"x": 116, "y": 208, "width": 93, "height": 23},
     "Submit", True, False),
    ("empty", {"x": 0, "y": 0, "width": 20, "height": 20},
     "Submit", False, None),
    ("near_offset", {"x": 90, "y": 190, "width": 40, "height": 20},
     "Submit", True, True),
    ("wrong_target", {"x": 376, "y": 208, "width": 85, "height": 23},
     "Submit", False, None),
]


def main():
    sys.path.insert(0, str(ROOT))
    from dgtf_engine.sa import vision
    rows = []
    t0 = time.time()
    for name, bbox, target, expect_ok, expect_repaired in CASES:
        r = vision._verify_or_repair_crop(str(IMG), target, bbox)
        ok = (bool(r.get("ok")) == expect_ok and
              (expect_repaired is None or
               bool(r.get("repaired")) == expect_repaired))
        rows.append({"case": name, "ok": ok, "result_ok": r.get("ok"),
                     "verified": r.get("verified"),
                     "repaired": r.get("repaired"),
                     "bbox": r.get("bbox")})
    passed = sum(1 for x in rows if x["ok"])
    out = {"schema": "dgtf.ground_repair.v1",
           "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "n": len(rows), "pass": passed,
           "elapsed_s": round(time.time() - t0, 1), "rows": rows}
    fp = ROOT / "docs" / "reports" / (
        "ground_repair_" + time.strftime("%Y%m%d_%H%M%S") + ".json")
    fp.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                  encoding="utf-8")
    print(json.dumps({"ok": True, "n": len(rows), "pass": passed,
                      "out": str(fp)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
