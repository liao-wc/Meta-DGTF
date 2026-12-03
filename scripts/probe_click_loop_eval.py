# -*- coding: utf-8 -*-
"""Probe -> click -> state change -> re-probe loop on a real site."""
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
        {"action": "click", "selectors": ["#login-button"]},
        {"action": "wait", "seconds": 4.0},
        {"action": "probe", "selector": "#add-to-cart-sauce-labs-backpack"},
        {"action": "click", "selector": "#add-to-cart-sauce-labs-backpack"},
        {"action": "wait", "seconds": 2.0},
        {"action": "probe", "selector": "#remove-sauce-labs-backpack"},
        {"action": "probe", "selector": ".shopping_cart_link"},
        {"action": "click", "selector": ".shopping_cart_link"},
        {"action": "wait", "seconds": 2.0},
    ], max_chars=4000)
    probes = r.get("probes") or []
    text = str(r.get("text") or "")
    before = str(probes[0].get("text") or "").lower() if probes else ""
    after = str(probes[1].get("text") or "").lower() if len(probes) > 1 else ""
    ok = (bool(r.get("ok")) and len(probes) >= 2 and
          "add to cart" in before and "remove" in after and
          "Sauce Labs Backpack" in text and "Checkout" in text)
    row = {"task": "probe_click_reprobe", "ok": ok,
           "elapsed_s": round(time.time() - t0, 1),
           "before_probe": probes[0] if probes else None,
           "after_probe": probes[1] if len(probes) > 1 else None,
           "final_text": text[:500], "error": r.get("error")}
    out = {"schema": "dgtf.probe_click_loop.v1",
           "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "n": 1, "pass": 1 if ok else 0, "rows": [row]}
    fp = ROOT / "docs" / "reports" / (
        "probe_click_loop_" + time.strftime("%Y%m%d_%H%M%S") + ".json")
    fp.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                  encoding="utf-8")
    print(json.dumps({"ok": True, "pass": out["pass"], "row": row,
                      "out": str(fp)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
