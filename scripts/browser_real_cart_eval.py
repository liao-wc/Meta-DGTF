# -*- coding: utf-8 -*-
"""Real-site multi-step task: login -> add to cart -> cart page."""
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
        {"action": "click", "selector": "#add-to-cart-sauce-labs-backpack"},
        {"action": "wait", "seconds": 1.0},
        {"action": "click", "selector": ".shopping_cart_link"},
        {"action": "wait", "seconds": 1.5},
    ], max_chars=4000)
    text = str(r.get("text") or "")
    ok = (bool(r.get("ok")) and "Sauce Labs Backpack" in text and
          "Your Cart" in text and "Checkout" in text)
    row = {"task": "login_add_to_cart", "ok": ok,
           "elapsed_s": round(time.time() - t0, 1),
           "url": r.get("url"), "text": text[:800],
           "done": r.get("done"), "error": r.get("error")}
    out = {"schema": "dgtf.browser_cart.v1",
           "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "n": 1, "pass": 1 if ok else 0, "rows": [row]}
    fp = ROOT / "docs" / "reports" / (
        "browser_real_cart_" + time.strftime("%Y%m%d_%H%M%S") + ".json")
    fp.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                  encoding="utf-8")
    print(json.dumps({"ok": True, "pass": out["pass"], "row": row,
                      "out": str(fp)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
