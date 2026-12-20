#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""GitHub outbound check: signed source ticket -> outbox GitHub issue comment."""
import json
import ssl
import sys
import threading
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASE = "https://127.0.0.1:8765"
TOKEN = (ROOT / "dgtf_memory" / ".access_token").read_text(encoding="utf-8").strip()
CTX = ssl._create_unverified_context()
SRC_PATH = ROOT / "dgtf_memory" / "agent_console" / "sources.json"
CH_PATH = ROOT / "dgtf_memory" / "agent_console" / "outbox_channels.json"
SRC_BACKUP = SRC_PATH.read_text(encoding="utf-8") if SRC_PATH.is_file() else None
CH_BACKUP = CH_PATH.read_text(encoding="utf-8") if CH_PATH.is_file() else None
RECEIVED = []


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(n)
        try:
            body = json.loads(raw.decode("utf-8"))
        except Exception:
            body = {"raw": raw.decode("utf-8", "replace")}
        RECEIVED.append({"path": self.path,
                         "authorization": self.headers.get("Authorization") or "",
                         "body": body})
        self.send_response(201)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(b'{"id": 1}')

    def log_message(self, *args):
        return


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

    srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        SRC_PATH.parent.mkdir(parents=True, exist_ok=True)
        SRC_PATH.write_text(json.dumps({
            "sources": [{"name": "gh-test", "type": "github",
                         "enabled": True, "secret": "test-secret",
                         "allowed_actors": ["tester"]}]
        }, ensure_ascii=False), encoding="utf-8")
        saved = req("/api/super_agent/outbox/channels", method="POST", data={
            "channels": [
                {"name": "file", "type": "file", "enabled": True,
                 "path": "dgtf_memory/agent_console/outbox_delivery.jsonl"},
                {"name": "github", "type": "github", "enabled": True,
                 "repo": "test/repo",
                 "api_base": "http://127.0.0.1:%d" % port,
                 "token": "dummy-token"},
            ]})
        gh = next((c for c in (saved.get("channels") or [])
                   if c.get("name") == "github"), {})
        check("channels.saved", saved.get("ok") and bool(gh.get("repo")),
              {"channels": saved.get("channels")})
        check("channels.token_hidden", "token" not in gh, gh)

        run = req("/api/super_agent/sources/webhook?source=gh-test",
                  method="POST",
                  headers={"X-SuperAgent-Secret": "test-secret"},
                  data={"task": "1+1=?", "actor": "tester",
                        "repository": {"full_name": "test/repo"},
                        "issue": {"number": 42},
                        "comment": {"id": "c1", "body": "1+1=?"}})
        r = run.get("run") or {}
        rid = str(r.get("id") or "")
        ctx = r.get("source_context") or {}
        check("source.ticket", run.get("ok") and r.get("status") == "done",
              {"id": rid, "kind": r.get("kind")})
        check("source.context", ctx.get("repo") == "test/repo"
              and int(ctx.get("issue_number") or 0) == 42, ctx)

        hit = None
        for _ in range(30):
            hit = next((x for x in RECEIVED
                        if x.get("path") == "/repos/test/repo/issues/42/comments"),
                       None)
            if hit:
                break
            time.sleep(1)
        check("github.received", hit is not None,
              {"port": port, "received": len(RECEIVED)})
        if hit:
            check("github.auth", hit.get("authorization") == "Bearer dummy-token",
                  hit.get("authorization"))
            body = hit.get("body") or {}
            check("github.body", "body" in body and bool(body.get("body")),
                  {"keys": list(body.keys())})

        row = None
        for _ in range(12):
            ob = req("/api/super_agent/outbox?limit=50")
            row = next((x for x in (ob.get("outbox") or [])
                        if str(x.get("ticket_id") or "") == rid), None)
            if row is not None and row.get("status") == "sent":
                break
            time.sleep(1)
        check("outbox.sent", bool(row) and row.get("status") == "sent",
              {k: (row or {}).get(k) for k in ("status", "attempts",
                                               "delivery_result")})
        out["ok"] = all(c["ok"] for c in out["checks"])
    finally:
        try:
            srv.shutdown()
        except Exception:
            pass
        try:
            if SRC_BACKUP is None:
                if SRC_PATH.exists():
                    SRC_PATH.unlink()
            else:
                SRC_PATH.write_text(SRC_BACKUP, encoding="utf-8")
            if CH_BACKUP is None:
                if CH_PATH.exists():
                    CH_PATH.unlink()
            else:
                CH_PATH.write_text(CH_BACKUP, encoding="utf-8")
        except Exception:
            pass
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
