# -*- coding: utf-8 -*-
"""Probe fallback selectors and optional probe failure."""
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGE_DIR = ROOT / "scripts" / "fixtures" / "web_task" / "auth"
PORT = 8908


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
            {"action": "probe", "selectors": ["#nope", "#submit"]},
            {"action": "probe", "selectors": ["#nope1", "#nope2"],
             "optional": True},
        ], max_chars=1000)
        probes = r.get("probes") or []
        errors = r.get("probe_errors") or []
        ok1 = (bool(r.get("ok")) and len(probes) == 1 and
               probes[0].get("selector") == "#submit" and
               "login" in str(probes[0].get("text") or "").lower() and
               len(errors) == 1)
        rows.append({"case": "fallback_and_optional", "ok": ok1,
                     "probes": probes, "probe_errors": errors,
                     "error": r.get("error")})
        r2 = wr.browser_sequence(url, [
            {"action": "probe", "selectors": ["#missing"]},
        ], max_chars=1000)
        ok2 = (not r2.get("ok") and
               r2.get("error") == "probe_not_found")
        rows.append({"case": "required_missing_aborts", "ok": ok2,
                     "error": r2.get("error")})
    finally:
        try:
            srv.terminate()
        except Exception:
            pass
    passed = sum(1 for x in rows if x["ok"])
    out = {"schema": "dgtf.probe_fallback.v1",
           "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "n": len(rows), "pass": passed,
           "elapsed_s": round(time.time() - t0, 1), "rows": rows}
    fp = ROOT / "docs" / "reports" / (
        "probe_fallback_" + time.strftime("%Y%m%d_%H%M%S") + ".json")
    fp.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                  encoding="utf-8")
    print(json.dumps({"ok": True, "n": len(rows), "pass": passed,
                      "out": str(fp)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
