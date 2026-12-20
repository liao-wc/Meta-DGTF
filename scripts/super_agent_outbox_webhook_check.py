#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Outbox webhook channel end-to-end check against a local mock receiver."""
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
CH_PATH = ROOT / "dgtf_memory" / "agent_console" / "outbox_channels.json"
BACKUP = CH_PATH.read_text(encoding="utf-8") if CH_PATH.is_file() else None
RECEIVED = []


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(n)
        try:
            RECEIVED.append(json.loads(raw.decode("utf-8")))
        except Exception:
            RECEIVED.append({"raw": raw.decode("utf-8", "replace")})
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"ok")

    def log_message(self, *args):
        return


def req(path, method="GET", data=None, timeout=60):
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

    srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    port = srv.server_address[1]
    thread = threading.Thread(target=srv.serve_forever, daemon=True)
    thread.start()
    try:
        cfg = {"channels": [
            {"name": "file", "type": "file", "enabled": True,
             "path": "dgtf_memory/agent_console/outbox_delivery.jsonl"},
            {"name": "mock", "type": "webhook", "enabled": True,
             "url": "http://127.0.0.1:%d/outbox" % port},
        ]}
        saved = req("/api/super_agent/outbox/channels", method="POST", data=cfg)
        check("channels.saved", saved.get("ok") and any(
            c.get("name") == "mock" for c in (saved.get("channels") or [])),
            saved.get("channels"))

        run = req("/api/super_agent/unified/run", method="POST",
                  data={"task": "1+1=?", "mode": "auto", "force": True})
        r = run.get("run") or {}
        rid = str(r.get("id") or "")
        check("run.done", run.get("ok") and r.get("status") == "done", rid)

        hit = None
        for _ in range(30):
            for item in RECEIVED:
                payload = item.get("payload") or {}
                if str(item.get("ticket_id") or "") == rid:
                    hit = item
                    break
            if hit:
                break
            time.sleep(1)
        check("webhook.received", hit is not None,
              {"port": port, "received": len(RECEIVED)})
        if hit:
            check("webhook.payload", (hit.get("payload") or {}).get("status") == "done"
                  and (hit.get("payload") or {}).get("final"),
                  {"ticket_id": hit.get("ticket_id"),
                   "kind": hit.get("kind"),
                   "channel": hit.get("channel")})
        ob = req("/api/super_agent/outbox?limit=50")
        row = next((x for x in (ob.get("outbox") or [])
                    if str(x.get("ticket_id") or "") == rid), None)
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
            if BACKUP is None:
                if CH_PATH.exists():
                    CH_PATH.unlink()
            else:
                CH_PATH.write_text(BACKUP, encoding="utf-8")
        except Exception:
            pass
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
