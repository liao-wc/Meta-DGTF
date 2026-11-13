#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Dynamic coordination snapshot acceptance."""
import json
import ssl
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASE = "https://127.0.0.1:8765"
TOKEN = (ROOT / "dgtf_memory" / ".access_token").read_text(encoding="utf-8").strip()
CTX = ssl._create_unverified_context()


def req(path, method="GET", data=None, timeout=30):
    url = BASE + path + ("&" if "?" in path else "?") + "t=" + TOKEN
    body = None
    headers = {}
    if data is not None:
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        headers["Content-Type"] = "application/json"
    request = urllib.request.Request(url, data=body, headers=headers, method=method)
    with urllib.request.urlopen(request, context=CTX, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def main():
    out = {"ok": False, "checks": []}

    def check(name, cond, detail=None):
        out["checks"].append({"name": name, "ok": bool(cond), "detail": detail})
        return bool(cond)

    try:
        snap = req("/api/super_agent/coordinator")
        cfg = snap.get("config") or {}
        check("coordinator.ok", snap.get("ok") is True
              and str(snap.get("auto_tune")).lower() in ("true", "false"),
              {"auto_tune": snap.get("auto_tune"), "config": cfg})
        lo = int(cfg.get("min") or 1)
        hi = int(cfg.get("max") or 3)
        check("coordinator.bounds", 1 <= lo <= hi <= 8
              and lo <= int(snap.get("recommended_max") or 0) <= hi
              and lo <= int(snap.get("current_max") or 0) <= hi,
              {"min": lo, "max": hi,
               "recommended": snap.get("recommended_max"),
               "current": snap.get("current_max")})
        check("coordinator.signals", isinstance(snap.get("local"), dict)
              and isinstance(snap.get("dsh"), dict)
              and isinstance(snap.get("running_by_kind"), dict),
              {"local": snap.get("local"), "dsh": snap.get("dsh"),
               "running_by_kind": snap.get("running_by_kind"),
               "team_pending": snap.get("team_pending"),
               "ticket_leases": snap.get("ticket_leases")})
        check("coordinator.metrics", isinstance(snap.get("metrics"), dict),
              snap.get("metrics"))
        out["ok"] = all(c["ok"] for c in out["checks"])
    except Exception as exc:  # noqa: BLE001
        out["error"] = type(exc).__name__ + ": " + str(exc)[:400]
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
