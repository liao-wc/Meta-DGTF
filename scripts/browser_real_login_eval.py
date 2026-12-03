# -*- coding: utf-8 -*-
"""Real public login form tasks (saucedemo + practice test automation)."""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

CASES = [
    ("saucedemo_correct", "https://www.saucedemo.com/", [
        {"action": "type", "selector": "#user-name", "text": "standard_user"},
        {"action": "type", "selector": "#password", "text": "secret_sauce"},
        {"action": "click", "selector": "#login-button"},
        {"action": "wait", "seconds": 2.0},
    ], "Sauce Labs Backpack"),
    ("practice_correct",
     "https://practicetestautomation.com/practice-test-login/", [
         {"action": "type", "selector": "#username", "text": "student"},
         {"action": "type", "selector": "#password", "text": "Password123"},
         {"action": "click", "selector": "#submit"},
         {"action": "wait", "seconds": 2.0},
     ], "Logged In Successfully"),
    ("saucedemo_wrong", "https://www.saucedemo.com/", [
        {"action": "type", "selector": "#user-name", "text": "standard_user"},
        {"action": "type", "selector": "#password", "text": "wrong_password"},
        {"action": "click", "selector": "#login-button"},
        {"action": "wait", "seconds": 2.0},
    ], "Epic sadface"),
]


def main():
    sys.path.insert(0, str(ROOT))
    from dgtf_engine.sa import web_research as wr
    rows = []
    t0 = time.time()
    for name, url, steps, expect in CASES:
        r = wr.browser_sequence(url, steps, max_chars=3000)
        text = str(r.get("text") or "")
        ok = bool(r.get("ok")) and expect in text
        rows.append({"case": name, "ok": ok, "expect": expect,
                     "url": r.get("url"), "text": text[:500],
                     "error": r.get("error")})
    passed = sum(1 for x in rows if x["ok"])
    out = {"schema": "dgtf.browser_real_login.v1",
           "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "n": len(rows), "pass": passed,
           "elapsed_s": round(time.time() - t0, 1), "rows": rows}
    fp = ROOT / "docs" / "reports" / (
        "browser_real_login_" + time.strftime("%Y%m%d_%H%M%S") + ".json")
    fp.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                  encoding="utf-8")
    print(json.dumps({"ok": True, "n": len(rows), "pass": passed,
                      "out": str(fp)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
