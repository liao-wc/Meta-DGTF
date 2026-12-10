# -*- coding: utf-8 -*-
"""Nested iframe: switch outer->inner, operate, back to top."""
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGE_DIR = ROOT / "scripts" / "fixtures" / "web_task" / "auth"
PORT = 8919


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
        base = "http://127.0.0.1:%d/nested_parent.html" % PORT
        r = wr.browser_sequence(base, [
            {"action": "switch_frame", "chain": ["#outer", "#inner"]},
            {"action": "type", "selector": "#name", "text": "SA_NEST"},
            {"action": "click", "selector": "#submit"},
            {"action": "wait", "seconds": 0.4},
            {"action": "probe", "selector": "#out"},
            {"action": "default_content"},
            {"action": "probe", "selector": "#otitle"},
        ], max_chars=500)
    finally:
        try:
            srv.terminate()
        except Exception:
            pass
    probes = r.get("probes") or []
    t_in = str((probes[0] or {}).get("text") or "") if probes else ""
    t_out = str((probes[1] or {}).get("text") or "") if len(probes) > 1 else ""
    done = r.get("done") or []
    ok = (bool(r.get("ok")) and t_in.strip() == "HELLO:SA_NEST" and
          t_out.strip() == "OUTER" and
          "switch_frame" in done and "default_content" in done)
    row = {"task": "nested_frame", "ok": ok,
           "elapsed_s": round(time.time() - t0, 1),
           "in_inner": t_in, "top": t_out, "done": done,
           "error": r.get("error")}
    out = {"schema": "dgtf.browser_nested_frame.v1",
           "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "n": 1, "pass": 1 if ok else 0, "rows": [row]}
    fp = ROOT / "docs" / "reports" / (
        "browser_nested_frame_" + time.strftime("%Y%m%d_%H%M%S") + ".json")
    fp.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                  encoding="utf-8")
    print(json.dumps({"ok": True, "pass": out["pass"], "row": row,
                      "out": str(fp)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
