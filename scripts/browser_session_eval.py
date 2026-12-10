# -*- coding: utf-8 -*-
"""Combined browser session: login -> new tab -> restart with profile."""
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGE_DIR = ROOT / "scripts" / "fixtures" / "web_task" / "auth"
PROFILE = ROOT / "dgtf_memory" / "evals" / "work" / "browser_session_profile"
PORT = 8904


def main():
    sys.path.insert(0, str(ROOT))
    from dgtf_engine.sa import web_research as wr
    shutil.rmtree(PROFILE, ignore_errors=True)
    PROFILE.mkdir(parents=True, exist_ok=True)
    srv = subprocess.Popen([sys.executable, "-m", "http.server",
                            str(PORT), "--bind", "127.0.0.1"],
                           cwd=str(PAGE_DIR),
                           stdout=subprocess.DEVNULL,
                           stderr=subprocess.DEVNULL,
                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    t0 = time.time()
    try:
        time.sleep(1.2)
        base = "http://127.0.0.1:%d/" % PORT
        r1 = wr.browser_sequence(base + "index.html", [
            {"action": "type", "selector": "#user", "text": "SA_AGENT"},
            {"action": "type", "selector": "#pass", "text": "secret"},
            {"action": "click", "selector": "#submit"},
            {"action": "wait", "seconds": 1.2},
            {"action": "click", "selector": "#newtab"},
            {"action": "wait", "seconds": 1.2},
            {"action": "switch_tab", "index": 1},
            {"action": "wait", "seconds": 0.5},
        ], max_chars=3000, profile_dir=str(PROFILE))
        r2 = wr.browser_sequence(base + "home.html", [
            {"action": "wait", "seconds": 0.6},
        ], max_chars=3000, profile_dir=str(PROFILE))
        text1 = str(r1.get("text") or "")
        text2 = str(r2.get("text") or "")
        ok = (bool(r1.get("ok")) and "DETAIL:SA_AGENT" in text1 and
              bool(r2.get("ok")) and "WELCOME:SA_AGENT" in text2)
        row = {"task": "login_newtab_profile_restart", "ok": ok,
               "elapsed_s": round(time.time() - t0, 1),
               "phase1_text": text1[:300], "phase2_text": text2[:300],
               "phase1_error": r1.get("error"),
               "phase2_error": r2.get("error")}
    finally:
        try:
            srv.terminate()
        except Exception:
            pass
        shutil.rmtree(PROFILE, ignore_errors=True)
    out = {"schema": "dgtf.browser_session.v1",
           "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "n": 1, "pass": 1 if row["ok"] else 0, "rows": [row]}
    fp = ROOT / "docs" / "reports" / (
        "browser_session_" + time.strftime("%Y%m%d_%H%M%S") + ".json")
    fp.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                  encoding="utf-8")
    print(json.dumps({"ok": True, "pass": out["pass"], "row": row,
                      "out": str(fp)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
