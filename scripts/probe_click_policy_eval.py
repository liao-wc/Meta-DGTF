# -*- coding: utf-8 -*-
"""Probe -> verify -> click policy on a real site; abort on probe failure."""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
URL = "https://httpbin.org/forms/post"


def main():
    sys.path.insert(0, str(ROOT))
    from dgtf_engine.sa import web_research as wr
    rows = []
    t0 = time.time()
    p = wr.browser_probe(URL, "button")
    verified = (bool(p.get("ok")) and bool(p.get("displayed")) and
                "submit" in str(p.get("text") or "").lower())
    r = wr.browser_sequence(URL, [
        {"action": "type", "selector": 'input[name="custname"]',
         "text": "SA_PROBE"},
        {"action": "type", "selector": 'input[name="custemail"]',
         "text": "probe@example.com"},
        {"action": "click", "selector": "button"},
        {"action": "wait", "seconds": 2.0},
    ], max_chars=8000) if verified else {"ok": False, "text": ""}
    text = str(r.get("text") or "")
    clicked = ('"custname": "SA_PROBE"' in text and
               '"custemail": "probe@example.com"' in text)
    rows.append({"case": "probe_verify_click", "ok": bool(verified and clicked),
                 "probe_ok": p.get("ok"), "probe_text": p.get("text"),
                 "verified": verified, "clicked": clicked})
    p2 = wr.browser_probe(URL, "#no-such-button-xyz")
    aborted = not bool(p2.get("ok"))
    rows.append({"case": "probe_fail_abort", "ok": aborted,
                 "probe_ok": p2.get("ok"), "error": p2.get("error")})
    passed = sum(1 for x in rows if x["ok"])
    out = {"schema": "dgtf.probe_click_policy.v1",
           "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "n": len(rows), "pass": passed,
           "elapsed_s": round(time.time() - t0, 1), "rows": rows}
    fp = ROOT / "docs" / "reports" / (
        "probe_click_policy_" + time.strftime("%Y%m%d_%H%M%S") + ".json")
    fp.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                  encoding="utf-8")
    print(json.dumps({"ok": True, "n": len(rows), "pass": passed,
                      "out": str(fp)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
