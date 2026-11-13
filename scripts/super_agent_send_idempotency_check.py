#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Idempotent main-session send by attempt_id (dry-run, no prompt sent)."""
import json
import ssl
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASE = "https://127.0.0.1:8765"
TOKEN = (ROOT / "dgtf_memory" / ".access_token").read_text(encoding="utf-8").strip()
CTX = ssl._create_unverified_context()


def post(path, data, timeout=30):
    req = urllib.request.Request(
        BASE + path + "?t=" + TOKEN,
        data=json.dumps(data, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, context=CTX, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def main():
    out = {"ok": False, "checks": []}

    def check(name, cond, detail=None):
        out["checks"].append({"name": name, "ok": bool(cond), "detail": detail})
        return bool(cond)

    try:
        aid = "send-idem-" + str(int(time.time() * 1000))
        payload = {"task": "发送幂等验收 dry-run", "mode": "now",
                   "dry_run": True, "attempt_id": aid}
        a = post("/api/dsh/governed", payload)
        b = post("/api/dsh/governed", payload)
        check("send_idem.first", a.get("ok") is True
              and not a.get("cached"), a)
        check("send_idem.second_cached", b.get("ok") is True
              and b.get("cached") is True, b)
        check("send_idem.same_session",
              str(a.get("session_id") or "") == str(b.get("session_id") or ""),
              {"a": a.get("session_id"), "b": b.get("session_id")})
        c = post("/api/dsh/governed", dict(payload,
                                            task="不同任务 dry-run"))
        check("send_idem.different_task_not_cached",
              not c.get("cached"), c)
        out["ok"] = all(c["ok"] for c in out["checks"])
    except Exception as exc:  # noqa: BLE001
        out["error"] = type(exc).__name__ + ": " + str(exc)[:400]
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
