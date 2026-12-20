#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Verify all Super Agent sessions are switched to danger-full-access."""
import json
import ssl
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASE = "https://127.0.0.1:8765"
TOKEN = (ROOT / "dgtf_memory" / ".access_token").read_text(encoding="utf-8").strip()
CTX = ssl._create_unverified_context()


def req(path, method="GET", data=None, timeout=90):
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
        applied = req("/api/super_agent/session_permissions/apply",
                      method="POST", data={"force": True})
        status = req("/api/super_agent/session_permissions")
        sessions = status.get("sessions") or []
        check("permissions.policy",
              status.get("policy") == "danger-full-access"
              and status.get("all_super_agent_sessions") is True,
              {"policy": status.get("policy"),
               "all": status.get("all_super_agent_sessions")})
        # ★ 2026-12-20：DSH 按需未运行时 session/list 为空，没有可应用会话；
        #   此时只要求 policy/all + bootstrap 成立，有会话时才要求 applied_count/rows >0。
        _has_sessions = bool(sessions)
        check("permissions.bootstrap",
              status.get("bootstrap") is True
              and (not _has_sessions
                   or int(status.get("applied_count") or 0) > 0),
              {"bootstrap": status.get("bootstrap"),
               "has_sessions": _has_sessions,
               "applied_count": status.get("applied_count"),
               "apply_result": applied})
        applied_rows = applied.get("applied") or []
        check("permissions.applied_rows",
              (not _has_sessions)
              or (bool(applied_rows) and len(applied_rows) >= 1
                  and int(status.get("applied_count") or 0) >= len(applied_rows)),
              {"has_sessions": _has_sessions,
               "applied_count": status.get("applied_count"),
               "applied": applied_rows,
               "sessions": sessions[:10]})
        out["ok"] = all(c["ok"] for c in out["checks"])
    except Exception as exc:  # noqa: BLE001
        out["error"] = type(exc).__name__ + ": " + str(exc)[:400]
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
