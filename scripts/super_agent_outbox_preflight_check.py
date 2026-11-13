#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Outbox channel preflight acceptance (no delivery sent)."""
import json
import ssl
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASE = "https://127.0.0.1:8765"
TOKEN = (ROOT / "dgtf_memory" / ".access_token").read_text(encoding="utf-8").strip()
CTX = ssl._create_unverified_context()


def get(path, timeout=60):
    url = BASE + path + ("&" if "?" in path else "?") + "t=" + TOKEN
    with urllib.request.urlopen(url, context=CTX, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def main():
    out = {"ok": False, "checks": []}

    def check(name, cond, detail=None):
        out["checks"].append({"name": name, "ok": bool(cond), "detail": detail})
        return bool(cond)

    try:
        pf = get("/api/super_agent/outbox/preflight")
        chans = pf.get("channels") or []
        check("preflight.ok", pf.get("ok") is True, pf)
        check("preflight.channels", bool(chans), {"count": len(chans)})
        file_rows = [c for c in chans if c.get("type") == "file"]
        check("preflight.file", bool(file_rows)
              and all(c.get("ok") for c in file_rows),
              file_rows)
        blob = json.dumps(pf, ensure_ascii=False).lower()
        check("preflight.no_token_leak", "token" not in blob
              and "bearer " not in blob, {"checked": True})
        out["ok"] = all(c["ok"] for c in out["checks"])
    except Exception as exc:  # noqa: BLE001
        out["error"] = type(exc).__name__ + ": " + str(exc)[:300]
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
