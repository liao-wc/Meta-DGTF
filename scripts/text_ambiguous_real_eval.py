# -*- coding: utf-8 -*-
"""Real-site duplicate text: pick second Add to cart by index."""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main():
    sys.path.insert(0, str(ROOT))
    from dgtf_engine.sa import web_research as wr
    t0 = time.time()
    r = wr.browser_sequence("https://www.saucedemo.com/", [
        {"action": "type", "selector": "#user-name", "text": "standard_user"},
        {"action": "type", "selector": "#password", "text": "secret_sauce"},
        {"action": "click", "selector": "#login-button"},
        {"action": "wait", "seconds": 3.0},
        {"action": "probe", "selectors": ["#missing"],
         "text_contains": "Add to cart", "index": 1},
        {"action": "click", "selectors": ["#missing"],
         "text_contains": "Add to cart", "index": 1},
        {"action": "wait", "seconds": 1.5},
        {"action": "probe", "selectors": ["#missing"],
         "text_contains": "Remove", "index": 0},
        {"action": "probe", "selectors": ["#missing"],
         "text_contains": "Add to cart", "index": 0},
    ], max_chars=3000)
    probes = r.get("probes") or []
    before = probes[0] if probes else {}
    after_remove = probes[1] if len(probes) > 1 else {}
    remaining = probes[2] if len(probes) > 2 else {}
    y0 = float((before.get("rect") or {}).get("y") or 0)
    y1 = float((after_remove.get("rect") or {}).get("y") or 0)
    ok = (bool(r.get("ok")) and
          int(before.get("match_count") or 0) >= 2 and
          int(after_remove.get("match_count") or 0) == 1 and
          int(remaining.get("match_count") or 0) >= 1 and
          "remove" in str(after_remove.get("id") or "") and
          abs(y0 - y1) < 5)
    row = {"task": "real_duplicate_text_index", "ok": ok,
           "elapsed_s": round(time.time() - t0, 1),
           "before": before, "after_remove": after_remove,
           "remaining": remaining, "error": r.get("error")}
    out = {"schema": "dgtf.text_ambiguous_real.v1",
           "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "n": 1, "pass": 1 if ok else 0, "rows": [row]}
    fp = ROOT / "docs" / "reports" / (
        "text_ambiguous_real_" + time.strftime("%Y%m%d_%H%M%S") + ".json")
    fp.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                  encoding="utf-8")
    print(json.dumps({"ok": True, "pass": out["pass"], "row": row,
                      "out": str(fp)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
