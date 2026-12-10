# -*- coding: utf-8 -*-
"""Element text fallback after id change."""
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGE_DIR = ROOT / "scripts" / "fixtures" / "web_task" / "relocate"
PORT = 8910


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
            {"action": "click", "selector": "#btn"},
            {"action": "wait", "seconds": 0.4},
            {"action": "probe", "selectors": ["#btn"],
             "text_contains": "Remove"},
            {"action": "click", "selectors": ["#btn"],
             "text_contains": "Remove"},
            {"action": "wait", "seconds": 0.4},
            {"action": "probe", "selectors": ["#btn-remove"],
             "text_contains": "Added"},
        ], max_chars=800)
    finally:
        try:
            srv.terminate()
        except Exception:
            pass
    probes = r.get("probes") or []
    texts = [str(p.get("text") or "") for p in probes]
    ok = (bool(r.get("ok")) and len(probes) == 2 and
          texts[0] == "Remove" and texts[1] == "Added" and
          str(probes[0].get("selector") or "").startswith("text:"))
    row = {"task": "text_relocate", "ok": ok,
           "elapsed_s": round(time.time() - t0, 1),
           "probes": probes, "probe_errors": r.get("probe_errors"),
           "error": r.get("error")}
    out = {"schema": "dgtf.text_relocate.v1",
           "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "n": 1, "pass": 1 if ok else 0, "rows": [row]}
    fp = ROOT / "docs" / "reports" / (
        "text_relocate_" + time.strftime("%Y%m%d_%H%M%S") + ".json")
    fp.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                  encoding="utf-8")
    print(json.dumps({"ok": True, "pass": out["pass"], "row": row,
                      "out": str(fp)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
