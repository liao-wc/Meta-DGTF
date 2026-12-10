# -*- coding: utf-8 -*-
"""Ambiguous text: pick nth match by index."""
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGE_DIR = ROOT / "scripts" / "fixtures" / "web_task" / "ambiguous"
PORT = 8911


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
            {"action": "probe", "selectors": ["#missing"],
             "text_contains": "Buy", "index": 2},
            {"action": "click", "selectors": ["#missing"],
             "text_contains": "Buy", "index": 2},
            {"action": "wait", "seconds": 0.4},
        ], max_chars=500)
    finally:
        try:
            srv.terminate()
        except Exception:
            pass
    probes = r.get("probes") or []
    p0 = probes[0] if probes else {}
    ok = (bool(r.get("ok")) and p0.get("id") == "b3" and
          p0.get("match_count") == 3 and p0.get("match_index") == 2 and
          "clicked:b3" in str(r.get("text") or ""))
    row = {"task": "ambiguous_text_index", "ok": ok,
           "elapsed_s": round(time.time() - t0, 1),
           "probe": p0, "text": str(r.get("text"))[:300],
           "error": r.get("error")}
    out = {"schema": "dgtf.text_ambiguous.v1",
           "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "n": 1, "pass": 1 if ok else 0, "rows": [row]}
    fp = ROOT / "docs" / "reports" / (
        "text_ambiguous_" + time.strftime("%Y%m%d_%H%M%S") + ".json")
    fp.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                  encoding="utf-8")
    print(json.dumps({"ok": True, "pass": out["pass"], "row": row,
                      "out": str(fp)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
