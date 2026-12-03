# -*- coding: utf-8 -*-
"""VLM gate stress: perturbed button crops + positive/negative expectations."""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
IMG = ROOT / "dgtf_memory" / "evals" / "vision_tasks" / "buttons.png"
OUTDIR = ROOT / "dgtf_memory" / "evals" / "work" / "vision_gate_stress"


def main():
    sys.path.insert(0, str(ROOT))
    from dgtf_engine.sa import vision
    from PIL import Image, ImageEnhance, ImageFilter
    OUTDIR.mkdir(parents=True, exist_ok=True)
    im = Image.open(IMG).convert("RGB")
    submit = im.crop((116, 208, 116 + 93, 208 + 23))
    cancel = im.crop((376, 208, 376 + 85, 208 + 23))
    variants = {}
    variants["submit_normal"] = submit
    variants["submit_dark"] = ImageEnhance.Brightness(submit).enhance(0.45)
    variants["submit_blur"] = submit.filter(ImageFilter.GaussianBlur(1.6))
    variants["submit_left_half"] = submit.crop((0, 0, submit.width // 2,
                                                submit.height))
    variants["cancel_normal"] = cancel
    paths = {}
    for name, img in variants.items():
        fp = OUTDIR / (name + ".png")
        img.save(fp, "PNG")
        paths[name] = fp
    cases = [
        ("submit_normal", "Submit", True),
        ("submit_dark", "Submit", True),
        ("submit_blur", "Submit", True),
        ("submit_left_half", "Submit", True),
        ("cancel_normal", "Cancel", True),
        ("submit_normal", "Cancel", False),
        ("cancel_normal", "Submit", False),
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
    out = {"schema": "dgtf.vision_gate_stress.v1",
           "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "n": len(rows), "pass": passed, "rows": rows}
    fp = ROOT / "docs" / "reports" / (
        "vision_gate_stress_" + time.strftime("%Y%m%d_%H%M%S") + ".json")
    fp.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                  encoding="utf-8")
    print(json.dumps({"ok": True, "n": len(rows), "pass": passed,
                      "out": str(fp)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
