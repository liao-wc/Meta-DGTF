# -*- coding: utf-8 -*-
"""Grounding bbox IoU against known GT on buttons.png."""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
IMG = ROOT / "dgtf_memory" / "evals" / "vision_tasks" / "buttons.png"
GT = {"Submit": (116.0, 208.0, 93.0, 23.0),
      "Cancel": (376.0, 208.0, 85.0, 23.0)}


def iou(a, b):
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    x1 = max(ax, bx)
    y1 = max(ay, by)
    x2 = min(ax + aw, bx + bw)
    y2 = min(ay + ah, by + bh)
    iw = max(0.0, x2 - x1)
    ih = max(0.0, y2 - y1)
    inter = iw * ih
    union = aw * ah + bw * bh - inter
    return round(inter / union, 4) if union > 0 else 0.0


def main():
    sys.path.insert(0, str(ROOT))
    from dgtf_engine.sa import vision
    rows = []
    t0 = time.time()
    for target, gt in GT.items():
        r = vision.ground_image(str(IMG), target, prefer_ocr=True)
        bb = r.get("bbox") or {}
        got = (bb.get("x"), bb.get("y"), bb.get("width"), bb.get("height"))
        score = (iou(gt, tuple(float(v or 0) for v in got))
                 if r.get("ok") and bb else 0.0)
        rows.append({"target": target, "ok": score >= 0.5,
                     "iou": score, "gt": list(gt), "pred": list(got),
                     "provider": r.get("provider"),
                     "error": r.get("error")})
    passed = sum(1 for x in rows if x["ok"])
    out = {"schema": "dgtf.bbox_iou.v1",
           "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "n": len(rows), "pass": passed,
           "mean_iou": round(sum(x["iou"] for x in rows) / len(rows), 4),
           "elapsed_s": round(time.time() - t0, 1), "rows": rows}
    fp = ROOT / "docs" / "reports" / (
        "bbox_iou_" + time.strftime("%Y%m%d_%H%M%S") + ".json")
    fp.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                  encoding="utf-8")
    print(json.dumps({"ok": True, "n": len(rows), "pass": passed,
                      "mean_iou": out["mean_iou"],
                      "out": str(fp)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
