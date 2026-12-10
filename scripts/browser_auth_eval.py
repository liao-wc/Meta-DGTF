# -*- coding: utf-8 -*-
"""Login-session + new-tab browser task."""
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGE_DIR = ROOT / "scripts" / "fixtures" / "web_task" / "auth"
PORT = 8902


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
            {"action": "type", "selector": "#user", "text": "SA_AGENT"},
            {"action": "type", "selector": "#pass", "text": "secret"},
            {"action": "click", "selector": "#submit"},
            {"action": "wait", "seconds": 1.2},
            {"action": "click", "selector": "#newtab"},
            {"action": "wait", "seconds": 1.2},
            {"action": "switch_tab", "index": 1},
            {"action": "wait", "seconds": 0.5},
        ], max_chars=4000)
        text = str(r.get("text") or "")
        ok = bool(r.get("ok")) and "DETAIL:SA_AGENT" in text
        row = {"task": "login_session_new_tab", "ok": ok,
               "elapsed_s": round(time.time() - t0, 1),
               "done": r.get("done"), "url": r.get("url"),
               "title": r.get("title"), "text": text[:800],
               "error": r.get("error")}
    finally:
        try:
            srv.terminate()
        except Exception:
            pass
    out = {"schema": "dgtf.browser_auth.v1",
           "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "n": 1, "pass": 1 if row["ok"] else 0, "rows": [row]}
    fp = ROOT / "docs" / "reports" / (
        "browser_auth_" + time.strftime("%Y%m%d_%H%M%S") + ".json")
    fp.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                  encoding="utf-8")
    print(json.dumps({"ok": True, "pass": out["pass"], "row": row,
                      "out": str(fp)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
