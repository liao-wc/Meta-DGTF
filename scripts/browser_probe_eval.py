# -*- coding: utf-8 -*-
"""Local browser probe task."""
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGE_DIR = ROOT / "scripts" / "fixtures" / "web_task" / "auth"
PORT = 8906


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
        base = "http://127.0.0.1:%d/index.html" % PORT
        checks = []
        for sel, tag in (("#submit", "button"), ("#user", "input")):
            r = wr.browser_probe(base, sel)
            rect = r.get("rect") or {}
            ok = (bool(r.get("ok")) and r.get("tag") == tag and
                  bool(r.get("displayed")) and
                  float(rect.get("width") or 0) > 0)
            checks.append({"selector": sel, "ok": ok,
                           "tag": r.get("tag"), "text": r.get("text"),
                           "rect": rect, "displayed": r.get("displayed"),
                           "enabled": r.get("enabled"),
                           "attrs": r.get("attrs"),
                           "error": r.get("error")})
    finally:
        try:
            srv.terminate()
        except Exception:
            pass
    ok_all = all(c["ok"] for c in checks)
    out = {"schema": "dgtf.browser_probe.v1",
           "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "n": len(checks), "pass": sum(1 for c in checks if c["ok"]),
           "ok": ok_all, "elapsed_s": round(time.time() - t0, 1),
           "rows": checks}
    fp = ROOT / "docs" / "reports" / (
        "browser_probe_" + time.strftime("%Y%m%d_%H%M%S") + ".json")
    fp.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                  encoding="utf-8")
    print(json.dumps({"ok": True, "pass": out["pass"], "n": out["n"],
                      "out": str(fp)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
