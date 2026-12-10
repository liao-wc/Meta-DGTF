# -*- coding: utf-8 -*-
"""Click fallback selectors and click-not-found abort."""
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGE_DIR = ROOT / "scripts" / "fixtures" / "web_task" / "auth"
PORT = 8909


def main():
    sys.path.insert(0, str(ROOT))
    from dgtf_engine.sa import web_research as wr
    srv = subprocess.Popen([sys.executable, "-m", "http.server",
                            str(PORT), "--bind", "127.0.0.1"],
                           cwd=str(PAGE_DIR),
                           stdout=subprocess.DEVNULL,
                           stderr=subprocess.DEVNULL,
                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    t0 = time.time()
    rows = []
    try:
        time.sleep(1.2)
        url = "http://127.0.0.1:%d/index.html" % PORT
        r = wr.browser_sequence(url, [
            {"action": "type", "selector": "#user", "text": "SA_AGENT"},
            {"action": "type", "selector": "#pass", "text": "secret"},
            {"action": "click", "selectors": ["#nope", "#submit"]},
            {"action": "wait", "seconds": 1.2},
        ], max_chars=1500)
        text = str(r.get("text") or "")
        ok1 = (bool(r.get("ok")) and "WELCOME:SA_AGENT" in text and
               "home.html" in str(r.get("url") or ""))
        rows.append({"case": "fallback_click_login", "ok": ok1,
                     "url": r.get("url"), "text": text[:300],
                     "error": r.get("error")})
        r2 = wr.browser_sequence(url, [
            {"action": "click", "selectors": ["#missing"]},
        ], max_chars=500)
        ok2 = (not r2.get("ok") and
               r2.get("error") == "click_not_found")
        rows.append({"case": "missing_click_aborts", "ok": ok2,
                     "error": r2.get("error")})
    finally:
        try:
            srv.terminate()
        except Exception:
            pass
    passed = sum(1 for x in rows if x["ok"])
    out = {"schema": "dgtf.click_fallback.v1",
           "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "n": len(rows), "pass": passed,
           "elapsed_s": round(time.time() - t0, 1), "rows": rows}
    fp = ROOT / "docs" / "reports" / (
        "click_fallback_" + time.strftime("%Y%m%d_%H%M%S") + ".json")
    fp.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                  encoding="utf-8")
    print(json.dumps({"ok": True, "n": len(rows), "pass": passed,
                      "out": str(fp)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
