#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Loopback GUI must auto-seed the token cookie and then access APIs."""
import http.cookiejar
import json
import ssl
import sys
import urllib.request

BASE = "https://127.0.0.1:8765"


def main():
    out = {"ok": False, "checks": []}

    def check(name, cond, detail=None):
        out["checks"].append({"name": name, "ok": bool(cond), "detail": detail})
        return bool(cond)

    try:
        jar = http.cookiejar.CookieJar()
        ctx = ssl._create_unverified_context()
        opener = urllib.request.build_opener(
            urllib.request.HTTPSHandler(context=ctx),
            urllib.request.HTTPCookieProcessor(jar))
        with opener.open(BASE + "/", timeout=30) as resp:
            html = resp.read(200)
            code = resp.status
        names = {c.name for c in jar}
        check("gui_auth.loopback_page", code == 200 and len(html) > 0,
              {"status": code, "bytes": len(html)})
        check("gui_auth.token_cookie", "dgtf_token" in names, sorted(names))
        with opener.open(BASE + "/api/health", timeout=30) as resp:
            health = json.loads(resp.read().decode("utf-8"))
        check("gui_auth.api_ok", health.get("ok") is True,
              {"ok": health.get("ok"),
               "version": (health.get("app") or {}).get("version")})
        out["ok"] = all(c["ok"] for c in out["checks"])
    except Exception as exc:  # noqa: BLE001
        out["error"] = type(exc).__name__ + ": " + str(exc)[:400]
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
