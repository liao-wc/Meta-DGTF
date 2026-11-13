#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Experience memory API: stats, recent, query (no secrets)."""
import json
import ssl
import sys
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASE = "https://127.0.0.1:8765"
TOKEN = (ROOT / "dgtf_memory" / ".access_token").read_text(encoding="utf-8").strip()
CTX = ssl._create_unverified_context()


def get(path):
    url = BASE + path + ("&" if "?" in path else "?") + "t=" + TOKEN
    with urllib.request.urlopen(url, context=CTX, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def main():
    out = {"ok": False, "checks": []}

    def check(name, cond, detail=None):
        out["checks"].append({"name": name, "ok": bool(cond), "detail": detail})
        return bool(cond)

    try:
        d = get("/api/super_agent/experience?limit=3")
        check("experience_api.ok", d.get("ok") is True, d)
        st = d.get("stats") or {}
        check("experience_api.stats",
              isinstance(st.get("total"), int) and "avg_quality" in st, st)
        check("experience_api.items", isinstance(d.get("items"), list),
              {"count": len(d.get("items") or [])})
        q = get("/api/super_agent/experience?q="
                + urllib.parse.quote("架构") + "&limit=3")
        check("experience_api.query", q.get("ok") is True
              and q.get("query") == "架构", {"count": len(q.get("items") or [])})
        out["ok"] = all(c["ok"] for c in out["checks"])
    except Exception as exc:  # noqa: BLE001
        out["error"] = type(exc).__name__ + ": " + str(exc)[:300]
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
