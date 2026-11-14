#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Audit archive retention state endpoint (read-only)."""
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
        url = BASE + "/api/super_agent/audit/retention?t=" + TOKEN
        with urllib.request.urlopen(url, context=CTX, timeout=30) as resp:
            d = json.loads(resp.read().decode("utf-8"))
        cfg = d.get("config") or {}
        check("audit_retention.ok", d.get("ok") is True, d)
        check("audit_retention.config", isinstance(cfg.get("enabled"), bool)
              and int(cfg.get("days") or 0) >= 1
              and int(cfg.get("max_archives") or 0) >= 1, cfg)
        check("audit_retention.archives",
              isinstance(d.get("archives"), list)
              and isinstance(d.get("archive_count"), int)
              and isinstance(d.get("archive_bytes"), int),
              {k: d.get(k) for k in ("archive_count", "archive_bytes")})
        out["ok"] = all(c["ok"] for c in out["checks"])
    except Exception as exc:  # noqa: BLE001
        out["error"] = type(exc).__name__ + ": " + str(exc)[:300]
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
