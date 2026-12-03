# -*- coding: utf-8 -*-
"""Context selection + element crop + local VLM read on a real site."""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main():
    sys.path.insert(0, str(ROOT))
    from dgtf_super_agent.src import web_research as wr
    from dgtf_engine.sa import vision
    t0 = time.time()
    r = wr.browser_sequence("https://www.saucedemo.com/", [
        {"action": "type", "selector": "#user-name", "text": "standard_user"},
        {"action": "type", "selector": "#password", "text": "secret_sauce"},
        {"action": "click", "selector": "#login-button"},
        {"action": "wait", "seconds": 3.0},
        {"action": "probe", "container_text": "Sauce Labs Bike Light",
         "text_contains": "Add to cart", "screenshot": True},
    ], max_chars=1500)
    probes = r.get("probes") or []
    p0 = probes[0] if probes else {}
    fp = Path(str(p0.get("screenshot_path") or ""))
    crop_ok = fp.is_file() and int(p0.get("crop_width") or 0) > 0
    v = vision.describe_image(
        str(fp), "What is the text on this button? Answer briefly.")
    vtext = str(v.get("text") or "")
    ok = (bool(r.get("ok")) and crop_ok and
          "add" in vtext.lower() and "cart" in vtext.lower())
    row = {"task": "context_visual_probe", "ok": ok,
           "elapsed_s": round(time.time() - t0, 1),
           "probe": {k: p0.get(k) for k in (
               "selector", "id", "text", "rect", "screenshot_path",
               "crop_width", "crop_height", "screenshot_error")},
           "vision": {"text": vtext[:300], "provider": v.get("provider")},
           "error": r.get("error")}
    out = {"schema": "dgtf.context_visual.v1",
           "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "n": 1, "pass": 1 if ok else 0, "rows": [row]}
    fpj = ROOT / "docs" / "reports" / (
        "context_visual_" + time.strftime("%Y%m%d_%H%M%S") + ".json")
    fpj.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                   encoding="utf-8")
    print(json.dumps({"ok": True, "pass": out["pass"], "row": row,
                      "out": str(fpj)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
