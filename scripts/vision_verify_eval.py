# -*- coding: utf-8 -*-
"""Local VLM yes/no verification on button crops."""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
IMG = ROOT / "dgtf_memory" / "evals" / "vision_tasks" / "buttons.png"
OUTDIR = ROOT / "dgtf_memory" / "evals" / "work" / "vision_verify_crops"


def main():
    sys.path.insert(0, str(ROOT))
    from dgtf_engine.sa import vision
    from PIL import Image
    OUTDIR.mkdir(parents=True, exist_ok=True)
    im = Image.open(IMG).convert("RGB")
    boxes = {"submit": (116, 208, 116 + 93, 208 + 23),
             "cancel": (376, 208, 376 + 85, 208 + 23)}
    crops = {}
    for name, box in boxes.items():
        fp = OUTDIR / ("crop_%s.png" % name)
        im.crop(box).save(fp, "PNG")
        crops[name] = fp
    cases = [
        ("submit_yes", "submit", "Does this button say Submit? "
                                 "Answer yes or no.", True),
        ("submit_no", "submit", "Does this button say Cancel? "
                                "Answer yes or no.", False),
        ("cancel_yes", "cancel", "Does this button say Cancel? "
                                 "Answer yes or no.", True),
    ]
    rows = []
    for name, crop, q, expect_yes in cases:
        t = time.time()
        r = vision.describe_image(str(crops[crop]), q)
        text = str(r.get("text") or "").strip()
        low = text.lower()
        yes = low.startswith("yes") or " yes" in low[:20]
        no = low.startswith("no") or " no" in low[:20]
        ok = (yes if expect_yes else no)
        rows.append({"case": name, "ok": ok, "expect_yes": expect_yes,
                     "text": text[:200],
                     "elapsed_s": round(time.time() - t, 1),
                     "provider": r.get("provider")})
    passed = sum(1 for x in rows if x["ok"])
    out = {"schema": "dgtf.vision_verify.v1",
           "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "n": len(rows), "pass": passed, "rows": rows}
    fp = ROOT / "docs" / "reports" / (
        "vision_verify_" + time.strftime("%Y%m%d_%H%M%S") + ".json")
    fp.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                  encoding="utf-8")
    print(json.dumps({"ok": True, "n": len(rows), "pass": passed,
                      "out": str(fp)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
