# -*- coding: utf-8 -*-
"""Multi-tab form: open, switch, type, submit, probe, close."""
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGE_DIR = ROOT / "scripts" / "fixtures" / "web_task" / "auth"
PORT = 8916


def main():
    sys.path.insert(0, str(ROOT))
    from dgtf_engine.sa import web_research as wr
    srv = subprocess.Popen([sys.executable, "-m", "http.server",
                            str(PORT), "--bind", "127.0.0.1"],
                           cwd=str(PAGE_DIR), stdout=subprocess.DEVNULL,
                           stderr=subprocess.DEVNULL,
                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    t0 = time.time()
    try:
        time.sleep(1.2)
        base = "http://127.0.0.1:%d/home.html" % PORT
        form = "http://127.0.0.1:%d/tabform.html" % PORT
        r = wr.browser_sequence(base, [
            {"action": "open_tab", "url": form},
            {"action": "switch_tab", "index": 1},
            {"action": "wait", "seconds": 0.4},
            {"action": "type", "selector": "#name", "text": "SA_TAB"},
            {"action": "click", "selector": "#submit"},
            {"action": "wait", "seconds": 0.4},
            {"action": "probe", "selector": "#out"},
            {"action": "close_tab"},
            {"action": "wait", "seconds": 0.4},
        ], max_chars=500)
    finally:
        try:
            srv.terminate()
        except Exception:
            pass
    probes = r.get("probes") or []
    text = str((probes[0] or {}).get("text") or "") if probes else ""
    done = r.get("done") or []
    ok = (bool(r.get("ok")) and text.strip() == "HELLO:SA_TAB" and
          all(x in done for x in ("open_tab", "switch_tab", "type",
                                  "click", "probe", "close_tab")) and
          "Home" in str(r.get("text") or ""))
    row = {"task": "multi_tab_form", "ok": ok,
           "elapsed_s": round(time.time() - t0, 1),
           "probe_text": text, "done": done,
           "final_text": str(r.get("text"))[:200],
           "error": r.get("error")}
    out = {"schema": "dgtf.browser_multitab_form.v1",
           "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "n": 1, "pass": 1 if ok else 0, "rows": [row]}
    fp = ROOT / "docs" / "reports" / (
        "browser_multitab_form_" + time.strftime("%Y%m%d_%H%M%S") + ".json")
    fp.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                  encoding="utf-8")
    print(json.dumps({"ok": True, "pass": out["pass"], "row": row,
                      "out": str(fp)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
