# -*- coding: utf-8 -*-
"""Visual probe: element crop screenshot + local VLM read."""
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGE_DIR = ROOT / "scripts" / "fixtures" / "web_task" / "auth"
PORT = 8907


def main():
    sys.path.insert(0, str(ROOT))
    from dgtf_engine.sa import web_research as wr
    from dgtf_engine.sa import vision
    srv = subprocess.Popen([sys.executable, "-m", "http.server",
                            str(PORT), "--bind", "127.0.0.1"],
                           cwd=str(PAGE_DIR),
                           stdout=subprocess.DEVNULL,
                           stderr=subprocess.DEVNULL,
                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    t0 = time.time()
    try:
        time.sleep(1.2)
        url = "http://127.0.0.1:%d/index.html" % PORT
        p = wr.browser_probe(url, "#submit", screenshot=True)
        fp = Path(str(p.get("screenshot_path") or ""))
        crop_ok = (bool(p.get("ok")) and fp.is_file() and
                   int(p.get("crop_width") or 0) > 0 and
                   int(p.get("crop_height") or 0) > 0)
        v = vision.describe_image(
            str(fp), "What is the text on this button? Answer briefly.")
        vtext = str(v.get("text") or "")
        vlm_ok = "login" in vtext.lower()
        ok = crop_ok and vlm_ok
        row = {"task": "visual_probe_button_crop", "ok": ok,
               "elapsed_s": round(time.time() - t0, 1),
               "probe": {"ok": p.get("ok"), "tag": p.get("tag"),
                         "text": p.get("text"),
                         "rect": p.get("rect"),
                         "screenshot_path": str(fp),
                         "crop_width": p.get("crop_width"),
                         "crop_height": p.get("crop_height"),
                         "screenshot_error": p.get("screenshot_error")},
               "vision": {"text": vtext[:300],
                          "provider": v.get("provider")}}
    finally:
        try:
            srv.terminate()
        except Exception:
            pass
    out = {"schema": "dgtf.visual_probe.v1",
           "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "n": 1, "pass": 1 if ok else 0, "rows": [row]}
    fpj = ROOT / "docs" / "reports" / (
        "visual_probe_" + time.strftime("%Y%m%d_%H%M%S") + ".json")
    fpj.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                   encoding="utf-8")
    print(json.dumps({"ok": True, "pass": out["pass"], "row": row,
                      "out": str(fpj)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
