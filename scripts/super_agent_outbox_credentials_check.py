#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""External channel credential readiness endpoint (no secret values)."""
import json
import ssl
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASE = "https://127.0.0.1:8765"
TOKEN = (ROOT / "dgtf_memory" / ".access_token").read_text(encoding="utf-8").strip()
CTX = ssl._create_unverified_context()


def main():
    out = {"ok": False, "checks": []}

    def check(name, cond, detail=None):
        out["checks"].append({"name": name, "ok": bool(cond), "detail": detail})
        return bool(cond)

    try:
        url = BASE + "/api/super_agent/outbox/credentials?t=" + TOKEN
        with urllib.request.urlopen(url, context=CTX, timeout=30) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        check("credentials.ok", data.get("ok") is True, data)
        check("credentials.flags",
              isinstance(data.get("github_configured"), bool)
              and isinstance(data.get("feishu_configured"), bool),
              {k: data.get(k) for k in ("github_configured",
                                        "feishu_configured")})
        raw = json.dumps(data, ensure_ascii=False).lower()
        check("credentials.no_secret_fields",
              '"token":' not in raw and '"webhook_url":' not in raw,
              "secret field names must not appear")
        check("credentials.channels", isinstance(data.get("channels"), list),
              {"count": len(data.get("channels") or [])})
        out["ok"] = all(c["ok"] for c in out["checks"])
    except Exception as exc:  # noqa: BLE001
        out["error"] = type(exc).__name__ + ": " + str(exc)[:300]
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
