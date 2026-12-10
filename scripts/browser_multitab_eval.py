# -*- coding: utf-8 -*-
"""Multi-tab: open, switch, probe, close, return."""
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGE_DIR = ROOT / "scripts" / "fixtures" / "web_task" / "auth"
PORT = 8915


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
        base = "http://127.0.0.1:%d/home.html" % PORT
        detail = "http://127.0.0.1:%d/details.html?name=SA_TAB" % PORT
        r = wr.browser_sequence(base, [
            {"action": "open_tab", "url": detail},
            {"action": "switch_tab", "index": 1},
            {"action": "wait", "seconds": 0.5},
            {"action": "probe", "selector": "#detail"},
            {"action": "close_tab"},
            {"action": "wait", "seconds": 0.5},
        ], max_chars=500)
    finally:
        try:
            srv.terminate()
        except Exception:
            pass
    probes = r.get("probes") or []
    text = str((probes[0] or {}).get("text") or "") if probes else ""
    done = r.get("done") or []
    ok = (bool(r.get("ok")) and "DETAIL:SA_TAB" in text and
          all(x in done for x in ("open_tab", "switch_tab", "probe",
                                  "close_tab")) and
          "Home" in str(r.get("text") or ""))
    row = {"task": "multi_tab_detail", "ok": ok,
           "elapsed_s": round(time.time() - t0, 1),
           "probe_text": text, "done": done,
           "final_text": str(r.get("text"))[:300],
           "tabs": len(r.get("probes") or []), "error": r.get("error")}
    out = {"schema": "dgtf.browser_multitab.v1",
           "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "n": 1, "pass": 1 if ok else 0, "rows": [row]}
    fp = ROOT / "docs" / "reports" / (
        "browser_multitab_" + time.strftime("%Y%m%d_%H%M%S") + ".json")
    fp.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                  encoding="utf-8")
    print(json.dumps({"ok": True, "pass": out["pass"], "row": row,
                      "out": str(fp)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
