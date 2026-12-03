# -*- coding: utf-8 -*-
"""Severe degradation VLM gate check (blur/occlusion/lowres)."""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
IMG = ROOT / "dgtf_memory" / "evals" / "vision_tasks" / "buttons.png"
OUTDIR = ROOT / "dgtf_memory" / "evals" / "work" / "vision_gate_degraded"


def main():
    sys.path.insert(0, str(ROOT))
    from dgtf_engine.sa import vision
    from PIL import Image, ImageEnhance, ImageFilter, ImageDraw
    OUTDIR.mkdir(parents=True, exist_ok=True)
    im = Image.open(IMG).convert("RGB")
    submit = im.crop((116, 208, 116 + 93, 208 + 23))
    variants = {}
    variants["heavy_blur"] = submit.filter(ImageFilter.GaussianBlur(3.2))
    occ = submit.copy()
    d = ImageDraw.Draw(occ)
    d.rectangle([int(occ.width * 0.55), 0, occ.width, occ.height],
                fill=(0, 0, 0))
    variants["occluded"] = occ
    low = submit.resize((max(1, submit.width // 4),
                         max(1, submit.height // 4)),
                        Image.BILINEAR)
    variants["lowres"] = low.resize(submit.size, Image.NEAREST)
    comb = ImageEnhance.Brightness(
        submit.filter(ImageFilter.GaussianBlur(1.8))).enhance(0.55)
    variants["combined"] = comb
    paths = {}
    for name, img in variants.items():
        fp = OUTDIR / (name + ".png")
        img.save(fp, "PNG")
        paths[name] = fp
    cases = [
        ("heavy_blur", "Submit", True),
        ("occluded", "Submit", True),
        ("lowres", "Submit", True),
        ("combined", "Submit", True),
        ("occluded", "Cancel", False),
    ]
    rows = []
    for name, exp, expect_yes in cases:
        q = ("Does this element show or match: %s ? Answer yes or no."
             % exp)
        t = time.time()
        r = vision.describe_image(str(paths[name]), q)
        text = str(r.get("text") or "").strip()
        low = text.lower()
        yes = low.startswith("yes") or " yes" in low[:20]
        no = low.startswith("no") or " no" in low[:20]
        ok = (yes if expect_yes else no)
        rows.append({"case": name + "|" + exp, "ok": ok,
                     "expect_yes": expect_yes, "text": text[:120],
                     "elapsed_s": round(time.time() - t, 1)})
    passed = sum(1 for x in rows if x["ok"])
    out = {"schema": "dgtf.vision_gate_degraded.v1",
           "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "n": len(rows), "pass": passed, "rows": rows}
    fp = ROOT / "docs" / "reports" / (
        "vision_gate_degraded_" + time.strftime("%Y%m%d_%H%M%S") + ".json")
    fp.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                  encoding="utf-8")
    print(json.dumps({"ok": True, "n": len(rows), "pass": passed,
                      "out": str(fp)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
