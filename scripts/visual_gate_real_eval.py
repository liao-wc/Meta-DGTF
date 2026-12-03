# -*- coding: utf-8 -*-
"""Real-site visual gate on saucedemo login button."""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
URL = "https://www.saucedemo.com/"


def main():
    sys.path.insert(0, str(ROOT))
    from dgtf_engine.sa import web_research as wr
    t0 = time.time()
    rows = []
    pos = wr.browser_visual_gate(URL, "#login-button", "Login")
    ok1 = (pos.get("gate") == "accepted" and bool(pos.get("clicked")) and
           bool(pos.get("screenshot_path")))
    rows.append({"case": "accept_login_click", "ok": ok1,
                 "gate": pos.get("gate"), "clicked": pos.get("clicked"),
                 "vision_text": pos.get("vision_text"),
                 "url": pos.get("url"),
                 "text": str(pos.get("text") or "")[:300],
                 "error": pos.get("error")})
    neg = wr.browser_visual_gate(URL, "#login-button", "Cancel")
    ok2 = (neg.get("gate") == "rejected" and not bool(neg.get("clicked")))
    rows.append({"case": "reject_no_click", "ok": ok2,
                 "gate": neg.get("gate"), "clicked": neg.get("clicked"),
                 "vision_text": neg.get("vision_text")})
    passed = sum(1 for x in rows if x["ok"])
    out = {"schema": "dgtf.visual_gate_real.v1",
           "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "n": len(rows), "pass": passed,
           "elapsed_s": round(time.time() - t0, 1), "rows": rows}
    fp = ROOT / "docs" / "reports" / (
        "visual_gate_real_" + time.strftime("%Y%m%d_%H%M%S") + ".json")
    fp.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                  encoding="utf-8")
    print(json.dumps({"ok": True, "n": len(rows), "pass": passed,
                      "out": str(fp)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
