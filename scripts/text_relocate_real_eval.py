# -*- coding: utf-8 -*-
"""Real-site text fallback relocation."""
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
        {"action": "probe", "selectors": ["#does-not-exist"],
         "text_contains": "Add to cart"},
        {"action": "click", "selectors": ["#does-not-exist"],
         "text_contains": "Add to cart"},
        {"action": "wait", "seconds": 1.5},
        {"action": "probe", "selectors": ["#does-not-exist"],
         "text_contains": "Remove"},
    ], max_chars=3000)
    probes = r.get("probes") or []
    t0t = str(probes[0].get("text") or "") if probes else ""
    t1t = str(probes[1].get("text") or "") if len(probes) > 1 else ""
    ok = (bool(r.get("ok")) and len(probes) >= 2 and
          t0t == "Add to cart" and t1t == "Remove" and
          str(probes[0].get("selector") or "").startswith("text:"))
    row = {"task": "real_text_relocate", "ok": ok,
           "elapsed_s": round(time.time() - t0, 1),
           "probes": probes, "error": r.get("error"),
           "url": r.get("url")}
    out = {"schema": "dgtf.text_relocate_real.v1",
           "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "n": 1, "pass": 1 if ok else 0, "rows": [row]}
    fp = ROOT / "docs" / "reports" / (
        "text_relocate_real_" + time.strftime("%Y%m%d_%H%M%S") + ".json")
    fp.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                  encoding="utf-8")
    print(json.dumps({"ok": True, "pass": out["pass"], "row": row,
                      "out": str(fp)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
