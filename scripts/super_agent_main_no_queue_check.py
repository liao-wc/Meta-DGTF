#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Acceptance: main DSH conversation submits immediately (dry-run, no prompt)."""
import json
import ssl
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASE = "https://127.0.0.1:8765"
TOKEN = (ROOT / "dgtf_memory" / ".access_token").read_text(encoding="utf-8").strip()
CTX = ssl._create_unverified_context()


def post(path, data, timeout=30):
    url = BASE + path + "?t=" + TOKEN
    req = urllib.request.Request(
        url, data=json.dumps(data, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, context=CTX, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def main():
    out = {"ok": False, "checks": []}

    def check(name, cond, detail=None):
        out["checks"].append({"name": name, "ok": bool(cond), "detail": detail})
        return bool(cond)

    try:
        r = post("/api/dsh/governed", {
            "task": "主会话不排队验收 dry-run",
            "mode": "now", "dry_run": True})
        check("main_no_queue.ok", r.get("ok") is True, r)
        check("main_no_queue.delivery_now",
              r.get("delivery") == "now", r.get("delivery"))
        check("main_no_queue.not_queued_text",
              "排队" not in str(r.get("text") or ""),
              {"text": r.get("text")})
        check("main_no_queue.requested_mode",
              r.get("requested_mode") == "now",
              r.get("requested_mode"))
        check("main_no_queue.effective_steer",
              r.get("effective_mode") == "steer",
              r.get("effective_mode"))
        out["ok"] = all(c["ok"] for c in out["checks"])
    except Exception as exc:  # noqa: BLE001
        out["error"] = type(exc).__name__ + ": " + str(exc)[:400]
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
