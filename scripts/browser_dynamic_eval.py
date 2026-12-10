# -*- coding: utf-8 -*-
"""Dynamic browser task: JS filter + async fetch."""
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGE_DIR = ROOT / "scripts" / "fixtures" / "web_task" / "dynamic"
PORT = 8901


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
            {"action": "type", "selector": "#q", "text": "beta"},
            {"action": "wait", "seconds": 0.6},
            {"action": "click", "selector": "#load"},
            {"action": "wait", "seconds": 1.6},
        ], max_chars=4000)
        text = str(r.get("text") or "")
        ok = (bool(r.get("ok")) and "LOADED:42" in text and
              "Alpha" not in text and "Beta" in text)
        row = {"task": "dynamic_filter_async", "ok": ok,
               "elapsed_s": round(time.time() - t0, 1),
               "done": r.get("done"), "text": text[:800],
               "error": r.get("error")}
    finally:
        try:
            srv.terminate()
        except Exception:
            pass
    out = {"schema": "dgtf.browser_dynamic.v1",
           "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "n": 1, "pass": 1 if row["ok"] else 0, "rows": [row]}
    fp = ROOT / "docs" / "reports" / (
        "browser_dynamic_" + time.strftime("%Y%m%d_%H%M%S") + ".json")
    fp.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                  encoding="utf-8")
    print(json.dumps({"ok": True, "pass": out["pass"], "row": row,
                      "out": str(fp)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
