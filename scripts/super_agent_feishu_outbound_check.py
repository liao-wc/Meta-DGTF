#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Feishu outbound check: Feishu-style source event -> outbox webhook card."""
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
        RECEIVED.append({"path": self.path, "body": body})
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(b'{"code":0,"msg":"ok"}')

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
            "sources": [{"name": "fs-test", "type": "feishu",
                         "enabled": True, "secret": "fs-secret",
                         "allowed_actors": ["ou_tester"]}]
        }, ensure_ascii=False), encoding="utf-8")
        saved = req("/api/super_agent/outbox/channels", method="POST", data={
            "channels": [
                {"name": "file", "type": "file", "enabled": True,
                 "path": "dgtf_memory/agent_console/outbox_delivery.jsonl"},
                {"name": "feishu", "type": "feishu", "enabled": True,
                 "webhook_url": "http://127.0.0.1:%d/open-apis/bot/v2/hook/test" % port},
            ]})
        fs = next((c for c in (saved.get("channels") or [])
                   if c.get("name") == "feishu"), {})
        check("channels.saved", saved.get("ok") and bool(fs.get("webhook_url")),
              {"channels": saved.get("channels")})

        run = req("/api/super_agent/sources/webhook?source=fs-test",
                  method="POST", headers={"X-SuperAgent-Secret": "fs-secret"},
                  data={"event": {
                      "type": "im.message.receive_v1",
                      "sender": {"sender_id": {"open_id": "ou_tester"}},
                      "message": {"chat_id": "chat-1", "message_id": "om-1",
                                  "content": json.dumps(
                                      {"text": "1+1=?"}, ensure_ascii=False)}}})
        r = run.get("run") or {}
        rid = str(r.get("id") or "")
        ctx = r.get("source_context") or {}
        check("source.ticket", run.get("ok") and r.get("status") == "done",
              {"id": rid, "kind": r.get("kind")})
        check("source.context", ctx.get("chat_id") == "chat-1"
              and ctx.get("message_id") == "om-1"
              and ctx.get("actor") == "ou_tester", ctx)

        hit = None
        for _ in range(30):
            hit = next((x for x in RECEIVED
                        if x.get("path") == "/open-apis/bot/v2/hook/test"), None)
            if hit:
                break
            time.sleep(1)
        check("feishu.received", hit is not None,
              {"port": port, "received": len(RECEIVED)})
        if hit:
            body = hit.get("body") or {}
            check("feishu.payload", body.get("msg_type") == "text"
                  and (body.get("content") or {}).get("text"),
                  {"msg_type": body.get("msg_type"),
                   "content": body.get("content")})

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
