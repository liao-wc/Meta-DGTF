# -*- coding: utf-8 -*-
"""vision_verify_bbox: crop + VLM pixel-level bbox verification."""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
IMG = ROOT / "dgtf_memory" / "evals" / "vision_tasks" / "buttons.png"
SUBMIT = (116, 208, 93, 23)
CANCEL = (376, 208, 85, 23)
CASES = [
    ("submit_match", SUBMIT, "Submit", True),
    ("submit_not_cancel", SUBMIT, "Cancel", False),
    ("cancel_match", CANCEL, "Cancel", True),
    ("empty_region", (0, 0, 20, 20), "Submit", False),
    ("out_of_bounds", (9999, 9999, 10, 10), "Submit", None),
]


def main():
    sys.path.insert(0, str(ROOT))
    from dgtf_engine.sa import vision
    rows = []
    t0 = time.time()
    for name, bbox, target, expect in CASES:
        r = vision.verify_bbox(str(IMG), bbox, target)
        if expect is None:
            ok = (not r.get("ok") and
                  r.get("error") == "bbox_out_of_bounds")
        else:
            ok = bool(r.get("ok")) and bool(r.get("match")) == expect
        rows.append({"case": name, "ok": ok, "expect": expect,
                     "result_ok": r.get("ok"), "match": r.get("match"),
                     "text": str(r.get("text"))[:160],
                     "crop_size": r.get("crop_size"),
                     "error": r.get("error")})
    passed = sum(1 for x in rows if x["ok"])
    out = {"schema": "dgtf.vision_verify_bbox.v1",
           "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "n": len(rows), "pass": passed,
           "elapsed_s": round(time.time() - t0, 1), "rows": rows}
    fp = ROOT / "docs" / "reports" / (
        "vision_verify_bbox_" + time.strftime("%Y%m%d_%H%M%S") + ".json")
    fp.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                  encoding="utf-8")
    print(json.dumps({"ok": True, "n": len(rows), "pass": passed,
                      "out": str(fp)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
