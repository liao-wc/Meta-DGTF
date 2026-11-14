#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Goal context must only be injected into the App main session, not children."""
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


def get(path, timeout=60):
    url = BASE + path + ("&" if "?" in path else "?") + "t=" + TOKEN
    last = None
    for _ in range(3):
        try:
            with urllib.request.urlopen(url, context=CTX,
                                        timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except Exception as exc:  # noqa: BLE001
            last = exc
            time.sleep(1.5)
    raise last


def main():
    out = {"ok": False, "checks": []}

    def check(name, cond, detail=None):
        out["checks"].append({"name": name, "ok": bool(cond), "detail": detail})
        return bool(cond)

    try:
        ast = get("/api/dsh/app_state")
        main_sid = str(((ast.get("state") or {}).get("main_session_id")) or "")
        main = get("/api/dsh/goal_scope?session_id=" + main_sid) if main_sid else {}
        child = get("/api/dsh/goal_scope?session_id=child-scope-check")
        check("goal_scope.main", bool(main_sid)
              and main.get("is_main") is True,
              main)
        check("goal_scope.child_not_injected",
              child.get("is_main") is False
              and child.get("goal_injected") is False
              and child.get("goal_block_chars") == 0,
              child)
        check("goal_scope.rule",
              "only_app_main_session" in str(child.get("rule") or ""),
              child.get("rule"))
        out["ok"] = all(c["ok"] for c in out["checks"])
    except Exception as exc:  # noqa: BLE001
        out["error"] = type(exc).__name__ + ": " + str(exc)[:400]
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
