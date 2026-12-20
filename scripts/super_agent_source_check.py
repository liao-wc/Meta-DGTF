#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Super Agent external Source acceptance: signed webhook -> ticket."""
import json
import ssl
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASE = "https://127.0.0.1:8765"
TOKEN = (ROOT / "dgtf_memory" / ".access_token").read_text(encoding="utf-8").strip()
CTX = ssl._create_unverified_context()
SRC_PATH = ROOT / "dgtf_memory" / "agent_console" / "sources.json"
BACKUP = SRC_PATH.read_text(encoding="utf-8") if SRC_PATH.is_file() else None


def req(path, method="GET", data=None, headers=None, timeout=60):
    url = BASE + path + ("&" if "?" in path else "?") + "t=" + TOKEN
    body = None
    hdrs = dict(headers or {})
    if data is not None:
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        hdrs.setdefault("Content-Type", "application/json")
    request = urllib.request.Request(url, data=body, headers=hdrs, method=method)
    with urllib.request.urlopen(request, context=CTX, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def main():
    out = {"ok": False, "checks": []}

    def check(name, cond, detail=None):
        out["checks"].append({"name": name, "ok": bool(cond), "detail": detail})
        return bool(cond)

    try:
        SRC_PATH.parent.mkdir(parents=True, exist_ok=True)
        SRC_PATH.write_text(json.dumps({
            "sources": [{"name": "test-hook", "type": "webhook",
                         "enabled": True, "secret": "test-secret",
                         "allowed_actors": ["tester"]}]
        }, ensure_ascii=False), encoding="utf-8")
        sources = req("/api/super_agent/sources")
        names = [s.get("name") for s in (sources.get("sources") or [])]
        check("sources.listed", sources.get("ok") and "test-hook" in names,
              names)

        run = req("/api/super_agent/sources/webhook?source=test-hook",
                  method="POST",
                  headers={"X-SuperAgent-Secret": "test-secret"},
                  data={"task": "1+1=?", "actor": "tester"})
        r = run.get("run") or {}
        mandate = r.get("mandate") or {}
        check("source.ticket", run.get("ok") and r.get("status") == "done",
              {"id": r.get("id"), "kind": r.get("kind"),
               "status": r.get("status")})
        check("source.mandate", mandate.get("source") == "webhook"
              and mandate.get("actor") == "tester",
              {k: mandate.get(k) for k in ("ticket_id", "source", "actor")})

        try:
            req("/api/super_agent/sources/webhook?source=test-hook",
                method="POST", headers={"X-SuperAgent-Secret": "bad"},
                data={"task": "1+1=?", "actor": "tester"})
            bad_code = 200
        except urllib.error.HTTPError as exc:
            bad_code = int(exc.code or 0)
        check("source.bad_secret", bad_code == 401, {"status": bad_code})

        try:
            req("/api/super_agent/sources/webhook?source=test-hook",
                method="POST", headers={"X-SuperAgent-Secret": "test-secret"},
                data={"task": "1+1=?", "actor": "intruder"})
            actor_code = 200
        except urllib.error.HTTPError as exc:
            actor_code = int(exc.code or 0)
        check("source.actor_denied", actor_code == 403, {"status": actor_code})
        out["ok"] = all(c["ok"] for c in out["checks"])
    finally:
        try:
            if BACKUP is None:
                SRC_PATH.unlink(missing_ok=True)
            else:
                SRC_PATH.write_text(BACKUP, encoding="utf-8")
        except Exception:
            pass
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
