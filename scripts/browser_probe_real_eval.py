# -*- coding: utf-8 -*-
"""Real-site browser probe then submit task (httpbin)."""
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
    p = wr.browser_probe(URL, "button")
    probe_ok = (bool(p.get("ok")) and p.get("tag") == "button" and
                bool(p.get("displayed")) and
                "submit" in str(p.get("text") or "").lower())
    r = wr.browser_sequence(URL, [
        {"action": "type", "selector": 'input[name="custname"]',
         "text": "SA_AGENT"},
        {"action": "type", "selector": 'input[name="custemail"]',
         "text": "sa@example.com"},
        {"action": "click", "selector": "button"},
        {"action": "wait", "seconds": 2.0},
    ], max_chars=12000)
    text = str(r.get("text") or "")
    submit_ok = (bool(r.get("ok")) and '"custname": "SA_AGENT"' in text and
                 '"custemail": "sa@example.com"' in text)
    ok = probe_ok and submit_ok
    row = {"task": "probe_then_submit", "ok": ok,
           "elapsed_s": round(time.time() - t0, 1),
           "probe": {"ok": p.get("ok"), "tag": p.get("tag"),
                     "text": p.get("text"), "displayed": p.get("displayed"),
                     "rect": p.get("rect"), "error": p.get("error")},
           "submit_url": r.get("url"),
           "submit_snippet": text[-600:], "submit_error": r.get("error")}
    out = {"schema": "dgtf.browser_probe_real.v1",
           "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "n": 1, "pass": 1 if ok else 0, "rows": [row]}
    fp = ROOT / "docs" / "reports" / (
        "browser_probe_real_" + time.strftime("%Y%m%d_%H%M%S") + ".json")
    fp.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                  encoding="utf-8")
    print(json.dumps({"ok": True, "pass": out["pass"], "row": row,
                      "out": str(fp)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
