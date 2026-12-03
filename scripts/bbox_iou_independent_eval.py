# -*- coding: utf-8 -*-
"""Independent bbox GT via rendered text metrics."""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "dgtf_memory" / "evals" / "work" / "bbox_independent.png"


def iou(a, b):
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    x1, y1 = max(ax, bx), max(ay, by)
    x2, y2 = min(ax + aw, bx + bw), min(ay + ah, by + bh)
    inter = max(0.0, x2 - x1) * max(0.0, y2 - y1)
    union = aw * ah + bw * bh - inter
    return round(inter / union, 4) if union > 0 else 0.0


def main():
    sys.path.insert(0, str(ROOT))
    from PIL import Image, ImageDraw, ImageFont
    from dgtf_engine.sa import vision
    font = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 48)
    im = Image.new("RGB", (900, 300), "white")
    d = ImageDraw.Draw(im)
    pos = {"Alpha": (100, 100), "Beta": (500, 100)}
    gt = {}
    for text, (x, y) in pos.items():
        d.text((x, y), text, fill="black", font=font)
        bb = d.textbbox((x, y), text, font=font)
        gt[text] = (float(bb[0]), float(bb[1]),
                    float(bb[2] - bb[0]), float(bb[3] - bb[1]))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    im.save(OUT, "PNG")
    rows = []
    t0 = time.time()
    for target, g in gt.items():
        r = vision.ground_image(str(OUT), target, prefer_ocr=True)
        bb = r.get("bbox") or {}
        got = (bb.get("x"), bb.get("y"), bb.get("width"), bb.get("height"))
        score = (iou(g, tuple(float(v or 0) for v in got))
                 if r.get("ok") and bb else 0.0)
        rows.append({"target": target, "ok": score >= 0.5, "iou": score,
                     "gt": list(g), "pred": list(got),
                     "provider": r.get("provider"),
                     "error": r.get("error")})
    passed = sum(1 for x in rows if x["ok"])
    out = {"schema": "dgtf.bbox_iou_independent.v1",
           "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "n": len(rows), "pass": passed,
           "mean_iou": round(sum(x["iou"] for x in rows) / len(rows), 4),
           "elapsed_s": round(time.time() - t0, 1), "rows": rows}
    fp = ROOT / "docs" / "reports" / (
        "bbox_iou_independent_" + time.strftime("%Y%m%d_%H%M%S") + ".json")
    fp.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                  encoding="utf-8")
    print(json.dumps({"ok": True, "n": len(rows), "pass": passed,
                      "mean_iou": out["mean_iou"],
                      "out": str(fp)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
