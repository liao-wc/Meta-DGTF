# -*- coding: utf-8 -*-
"""Local VLM relational tasks (no paid API)."""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
IMG = ROOT / "dgtf_memory" / "evals" / "vision_tasks" / "icons.png"


def main():
    sys.path.insert(0, str(ROOT))
    from dgtf_engine.sa import vision
    if not IMG.is_file():
        print(json.dumps({"ok": False, "error": "icons.png missing"}))
        return 1
    cases = [
        ("count_shapes", "How many shapes are in this image? "
                         "Answer with a single number.", ("3",)),
        ("leftmost_color", "What color is the leftmost shape? "
                           "Answer with one word.", ("red", "红")),
        ("rightmost_shape", "What shape is the rightmost shape? "
                            "Answer with one word.", ("triangle", "三角")),
    ]
    rows = []
    for name, prompt, expects in cases:
        t = time.time()
        r = vision.describe_image(str(IMG), prompt)
        text = str(r.get("text") or "")
        low = text.lower()
        ok = any(e.lower() in low for e in expects)
        rows.append({"task": name, "ok": ok, "expects": list(expects),
                     "text": text[:300],
                     "elapsed_s": round(time.time() - t, 1),
                     "provider": r.get("provider")})
    passed = sum(1 for x in rows if x["ok"])
    out = {"schema": "dgtf.vision.relational.v1",
           "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "provider": vision.provider_status(),
           "n": len(rows), "pass": passed, "rows": rows}
    fp = ROOT / "docs" / "reports" / (
        "vision_relational_" + time.strftime("%Y%m%d_%H%M%S") + ".json")
    fp.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                  encoding="utf-8")
    print(json.dumps({"ok": True, "n": len(rows), "pass": passed,
                      "out": str(fp)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
