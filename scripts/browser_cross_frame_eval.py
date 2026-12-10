# -*- coding: utf-8 -*-
"""Cross-origin iframe: different ports, operate inside, back to top."""
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGE_DIR = ROOT / "scripts" / "fixtures" / "web_task" / "auth"


def main():
    sys.path.insert(0, str(ROOT))
    from dgtf_engine.sa import web_research as wr
    s0 = subprocess.Popen([sys.executable, "-m", "http.server", "8920",
                           "--bind", "127.0.0.1"], cwd=str(PAGE_DIR),
                          stdout=subprocess.DEVNULL,
                          stderr=subprocess.DEVNULL,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    s1 = subprocess.Popen([sys.executable, "-m", "http.server", "8921",
                           "--bind", "127.0.0.1"], cwd=str(PAGE_DIR),
                          stdout=subprocess.DEVNULL,
                          stderr=subprocess.DEVNULL,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    t0 = time.time()
    try:
        time.sleep(1.2)
        base = "http://127.0.0.1:8920/cross_parent.html"
        r = wr.browser_sequence(base, [
            {"action": "switch_frame", "selector": "#cf"},
            {"action": "type", "selector": "#cname", "text": "CROSS"},
            {"action": "click", "selector": "#csubmit"},
            {"action": "wait", "seconds": 0.5},
            {"action": "probe", "selector": "#cout"},
            {"action": "default_content"},
            {"action": "probe", "selector": "#ptitle"},
        ], max_chars=500)
    finally:
        for s in (s0, s1):
            try:
                s.terminate()
            except Exception:
                pass
    probes = r.get("probes") or []
    t_in = str((probes[0] or {}).get("text") or "") if probes else ""
    t_out = str((probes[1] or {}).get("text") or "") if len(probes) > 1 else ""
    ok = (bool(r.get("ok")) and t_in.strip() == "HELLO:CROSS" and
          t_out.strip() == "CROSS PARENT")
    row = {"task": "cross_origin_frame", "ok": ok,
           "elapsed_s": round(time.time() - t0, 1),
           "in_frame": t_in, "top": t_out, "error": r.get("error")}
    out = {"schema": "dgtf.browser_cross_frame.v1",
           "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "n": 1, "pass": 1 if ok else 0, "rows": [row]}
    fp = ROOT / "docs" / "reports" / (
        "browser_cross_frame_" + time.strftime("%Y%m%d_%H%M%S") + ".json")
    fp.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                  encoding="utf-8")
    print(json.dumps({"ok": True, "pass": out["pass"], "row": row,
                      "out": str(fp)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
