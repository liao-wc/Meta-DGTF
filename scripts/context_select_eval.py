# -*- coding: utf-8 -*-
"""Context-aware selection: button inside product card by nearby product name."""
import json
import sys
import time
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
        {"action": "wait", "seconds": 3.0},
        {"action": "click", "container_text": "Sauce Labs Bike Light",
         "text_contains": "Add to cart"},
        {"action": "wait", "seconds": 1.5},
        {"action": "probe", "container_text": "Sauce Labs Bike Light",
         "text_contains": "Remove"},
        {"action": "probe", "container_text": "Sauce Labs Backpack",
         "text_contains": "Add to cart"},
    ], max_chars=2500)
    probes = r.get("probes") or []
    p0 = probes[0] if probes else {}
    p1 = probes[1] if len(probes) > 1 else {}
    ok = (bool(r.get("ok")) and
          "remove" in str(p0.get("id") or "") and
          "bike-light" in str(p0.get("id") or "") and
          "add-to-cart" in str(p1.get("id") or "") and
          "backpack" in str(p1.get("id") or "") and
          int(p0.get("match_count") or 0) == 1)
    row = {"task": "context_product_card", "ok": ok,
           "elapsed_s": round(time.time() - t0, 1),
           "bike_remove": p0, "backpack_add": p1, "error": r.get("error")}
    out = {"schema": "dgtf.context_select.v1",
           "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "n": 1, "pass": 1 if ok else 0, "rows": [row]}
    fp = ROOT / "docs" / "reports" / (
        "context_select_" + time.strftime("%Y%m%d_%H%M%S") + ".json")
    fp.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                  encoding="utf-8")
    print(json.dumps({"ok": True, "pass": out["pass"], "row": row,
                      "out": str(fp)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
