# -*- coding: utf-8 -*-
"""Local browser navigation: back/forward/refresh."""
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGE_DIR = ROOT / "scripts" / "fixtures" / "web_task" / "multi"
PORT = 8905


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
    try:
        time.sleep(1.2)
        url = "http://127.0.0.1:%d/index.html" % PORT
        r = wr.browser_sequence(url, [
            {"action": "type", "selector": "#name", "text": "SA_AGENT"},
            {"action": "click", "selector": "#submit"},
            {"action": "wait", "seconds": 1.0},
            {"action": "back"},
            {"action": "wait", "seconds": 0.5},
            {"action": "forward"},
            {"action": "wait", "seconds": 1.0},
            {"action": "refresh"},
            {"action": "wait", "seconds": 1.0},
        ], max_chars=3000)
        text = str(r.get("text") or "")
        ok = (bool(r.get("ok")) and "WELCOME:SA_AGENT" in text and
              all(x in (r.get("done") or []) for x in ("back", "forward",
                                                       "refresh")))
        row = {"task": "back_forward_refresh", "ok": ok,
               "elapsed_s": round(time.time() - t0, 1),
               "done": r.get("done"), "text": text[:500],
               "error": r.get("error")}
    finally:
        try:
            srv.terminate()
        except Exception:
            pass
    out = {"schema": "dgtf.browser_nav.v1",
           "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "n": 1, "pass": 1 if row["ok"] else 0, "rows": [row]}
    fp = ROOT / "docs" / "reports" / (
        "browser_nav_" + time.strftime("%Y%m%d_%H%M%S") + ".json")
    fp.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                  encoding="utf-8")
    print(json.dumps({"ok": True, "pass": out["pass"], "row": row,
                      "out": str(fp)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
