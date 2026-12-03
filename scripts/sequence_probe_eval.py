# -*- coding: utf-8 -*-
"""In-session probe + click multi-step on a real site."""
import json
import sys
import time

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main():
    sys.path.insert(0, str(ROOT))
    from dgtf_super_agent.src import web_research as wr
    t0 = time.time()
    r = wr.browser_sequence("https://www.saucedemo.com/", [
        {"action": "type", "selector": "#user-name", "text": "standard_user"},
        {"action": "type", "selector": "#password", "text": "secret_sauce"},
        {"action": "click", "selector": "#login-button"},
        {"action": "wait", "seconds": 1.5},
        {"action": "probe", "selector": "#add-to-cart-sauce-labs-backpack"},
        {"action": "click", "selector": "#add-to-cart-sauce-labs-backpack"},
        {"action": "wait", "seconds": 1.0},
        {"action": "probe", "selector": ".shopping_cart_link"},
        {"action": "click", "selector": ".shopping_cart_link"},
        {"action": "wait", "seconds": 1.5},
    ], max_chars=4000)
    text = str(r.get("text") or "")
    probes = r.get("probes") or []
    probe_ok = (len(probes) == 2 and
                "add to cart" in str(probes[0].get("text") or "").lower() and
                bool(probes[1].get("displayed")))
    ok = bool(r.get("ok")) and probe_ok and \
        "Sauce Labs Backpack" in text and "Checkout" in text
    row = {"task": "in_session_probe_click", "ok": ok,
           "elapsed_s": round(time.time() - t0, 1),
           "probes": probes, "done": r.get("done"),
           "url": r.get("url"), "text": text[:600], "error": r.get("error")}
    out = {"schema": "dgtf.sequence_probe.v1",
           "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "n": 1, "pass": 1 if ok else 0, "rows": [row]}
    fp = ROOT / "docs" / "reports" / (
        "sequence_probe_" + time.strftime("%Y%m%d_%H%M%S") + ".json")
    fp.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                  encoding="utf-8")
    print(json.dumps({"ok": True, "pass": out["pass"], "row": row,
                      "out": str(fp)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
