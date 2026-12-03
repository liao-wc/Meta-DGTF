# -*- coding: utf-8 -*-
"""Real-site visual probe: httpbin button crop + local VLM read."""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
URL = "https://httpbin.org/forms/post"


def main():
    sys.path.insert(0, str(ROOT))
    from dgtf_super_agent.src import web_research as wr
    from dgtf_engine.sa import vision
    t0 = time.time()
    p = wr.browser_probe(URL, "button", screenshot=True)
    fp = Path(str(p.get("screenshot_path") or ""))
    crop_ok = (bool(p.get("ok")) and fp.is_file() and
               int(p.get("crop_width") or 0) > 0)
    v = vision.describe_image(
        str(fp), "What is the text on this button? Answer briefly.")
    vtext = str(v.get("text") or "")
    vlm_ok = "submit" in vtext.lower() or "order" in vtext.lower()
    ok = crop_ok and vlm_ok
    row = {"task": "real_visual_probe_button", "ok": ok,
           "elapsed_s": round(time.time() - t0, 1),
           "probe": {"ok": p.get("ok"), "tag": p.get("tag"),
                     "text": p.get("text"),
                     "rect": p.get("rect"),
                     "screenshot_path": str(fp),
                     "crop_width": p.get("crop_width"),
                     "crop_height": p.get("crop_height"),
                     "screenshot_error": p.get("screenshot_error")},
           "vision": {"text": vtext[:300], "provider": v.get("provider")}}
    out = {"schema": "dgtf.visual_probe_real.v1",
           "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "n": 1, "pass": 1 if ok else 0, "rows": [row]}
    fpj = ROOT / "docs" / "reports" / (
        "visual_probe_real_" + time.strftime("%Y%m%d_%H%M%S") + ".json")
    fpj.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                   encoding="utf-8")
    print(json.dumps({"ok": True, "pass": out["pass"], "row": row,
                      "out": str(fpj)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
