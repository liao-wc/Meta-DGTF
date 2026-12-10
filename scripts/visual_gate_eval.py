# -*- coding: utf-8 -*-
"""Visual gate: VLM verdict decides whether to click."""
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGE_DIR = ROOT / "scripts" / "fixtures" / "web_task" / "gate"
PORT = 8912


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
        pos = wr.browser_visual_gate(url, "#go", "Continue")
        ok1 = (pos.get("gate") == "accepted" and
               bool(pos.get("clicked")) and
               "clicked:go" in str(pos.get("text") or ""))
        rows.append({"case": "accept_click", "ok": ok1,
                     "gate": pos.get("gate"),
                     "vision_text": pos.get("vision_text"),
                     "clicked": pos.get("clicked"),
                     "text": str(pos.get("text"))[:200]})
        neg = wr.browser_visual_gate(url, "#go", "Cancel")
        ok2 = (neg.get("gate") == "rejected" and
               not bool(neg.get("clicked")))
        rows.append({"case": "reject_no_click", "ok": ok2,
                     "gate": neg.get("gate"),
                     "vision_text": neg.get("vision_text"),
                     "clicked": neg.get("clicked")})
    finally:
        try:
            srv.terminate()
        except Exception:
            pass
    passed = sum(1 for x in rows if x["ok"])
    out = {"schema": "dgtf.visual_gate.v1",
           "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "n": len(rows), "pass": passed,
           "elapsed_s": round(time.time() - t0, 1), "rows": rows}
    fp = ROOT / "docs" / "reports" / (
        "visual_gate_" + time.strftime("%Y%m%d_%H%M%S") + ".json")
    fp.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                  encoding="utf-8")
    print(json.dumps({"ok": True, "n": len(rows), "pass": passed,
                      "out": str(fp)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
