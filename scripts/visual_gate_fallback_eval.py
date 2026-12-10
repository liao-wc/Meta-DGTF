# -*- coding: utf-8 -*-
"""Visual gate with DOM text fallback under blur."""
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GATE_DIR = ROOT / "scripts" / "fixtures" / "web_task" / "gate"
BLUR_DIR = ROOT / "scripts" / "fixtures" / "web_task" / "gate_blur"
P1, P2 = 8913, 8914


def start(d, p):
    return subprocess.Popen([sys.executable, "-m", "http.server", str(p),
                             "--bind", "127.0.0.1"], cwd=str(d),
                            stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL,
                                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


def main():
    sys.path.insert(0, str(ROOT))
    from dgtf_engine.sa import web_research as wr
    s1, s2 = start(GATE_DIR, P1), start(BLUR_DIR, P2)
    t0 = time.time()
    rows = []
    try:
        time.sleep(1.2)
        u1 = "http://127.0.0.1:%d/index.html" % P1
        u2 = "http://127.0.0.1:%d/index.html" % P2
        a = wr.browser_visual_gate(u1, "#go", "Continue")
        rows.append({"case": "normal_accept",
                     "ok": a.get("gate") == "accepted" and
                           bool(a.get("clicked")),
                     "gate": a.get("gate"), "vision_text": a.get("vision_text"),
                     "clicked": a.get("clicked")})
        b = wr.browser_visual_gate(u2, "#go", "Continue")
        rows.append({"case": "blur_accept_fallback",
                     "ok": (bool(b.get("clicked")) and
                            str(b.get("gate") or "").startswith("accepted")),
                     "gate": b.get("gate"), "vision_text": b.get("vision_text"),
                     "text_fallback": b.get("text_fallback"),
                     "clicked": b.get("clicked")})
        c = wr.browser_visual_gate(u2, "#go", "Cancel")
        rows.append({"case": "blur_reject",
                     "ok": c.get("gate") == "rejected" and
                           not bool(c.get("clicked")),
                     "gate": c.get("gate"), "vision_text": c.get("vision_text"),
                     "clicked": c.get("clicked")})
    finally:
        for s in (s1, s2):
            try:
                s.terminate()
            except Exception:
                pass
    passed = sum(1 for x in rows if x["ok"])
    out = {"schema": "dgtf.visual_gate_fallback.v1",
           "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "n": len(rows), "pass": passed,
           "elapsed_s": round(time.time() - t0, 1), "rows": rows}
    fp = ROOT / "docs" / "reports" / (
        "visual_gate_fallback_" + time.strftime("%Y%m%d_%H%M%S") + ".json")
    fp.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                  encoding="utf-8")
    print(json.dumps({"ok": True, "n": len(rows), "pass": passed,
                      "out": str(fp)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
