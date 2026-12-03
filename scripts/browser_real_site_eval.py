# -*- coding: utf-8 -*-
"""Real-site browser form task on httpbin.org."""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
URL = "https://httpbin.org/forms/post"


def main():
    sys.path.insert(0, str(ROOT))
    from dgtf_engine.sa import web_research as wr
    t0 = time.time()
    r = wr.browser_sequence(URL, [
        {"action": "type", "selector": 'input[name="custname"]',
         "text": "SA_AGENT"},
        {"action": "type", "selector": 'input[name="custemail"]',
         "text": "sa@example.com"},
        {"action": "type", "selector": 'textarea[name="comments"]',
         "text": "real-site-test"},
        {"action": "click", "selector": "button"},
        {"action": "wait", "seconds": 2.0},
    ], max_chars=12000)
    text = str(r.get("text") or "")
    ok = (bool(r.get("ok")) and '"custname": "SA_AGENT"' in text and
          '"custemail": "sa@example.com"' in text and
          '"comments": "real-site-test"' in text)
    row = {"task": "httpbin_form_submit", "ok": ok,
           "elapsed_s": round(time.time() - t0, 1),
           "url": r.get("url"), "error": r.get("error"),
           "snippet": text[-1200:]}
    out = {"schema": "dgtf.browser_real_site.v1",
           "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "n": 1, "pass": 1 if ok else 0, "rows": [row]}
    fp = ROOT / "docs" / "reports" / (
        "browser_real_site_" + time.strftime("%Y%m%d_%H%M%S") + ".json")
    fp.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                  encoding="utf-8")
    print(json.dumps({"ok": True, "pass": out["pass"], "row": row,
                      "out": str(fp)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
