# -*- coding: utf-8 -*-
"""自建局域网 TSA 服务：POST /api/timestamp {"hash": "..."}。"""
from __future__ import annotations
import argparse, json, sys, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "dgtf_engine"))
from dgtf_v2.tsa_lan import make_token, public_key_b64, load_or_create_token, KEY_PATH  # noqa: E402

TOKEN = load_or_create_token()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def _json(self, obj, code=200):
        raw = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        if self.path.startswith("/api/health"):
            return self._json({"ok": True, "service": "dgtf-tsa-lan",
                               "key_id": public_key_b64()})
        if self.path.startswith("/api/public_key"):
            return self._json({"ok": True, "public_key": public_key_b64()})
        return self._json({"ok": False, "error": "not found"}, 404)

    def do_POST(self):
        if not self.path.startswith("/api/timestamp"):
            return self._json({"ok": False, "error": "not found"}, 404)
        try:
            import hmac
            supplied = str(self.headers.get("X-TSA-Token") or "")
            if not hmac.compare_digest(supplied, TOKEN):
                return self._json({"ok": False, "error": "unauthorized"}, 403)
            n = int(self.headers.get("Content-Length") or 0)
            if n < 0 or n > 4096:
                return self._json({"ok": False, "error": "too_large"}, 413)
            data = json.loads(self.rfile.read(n).decode("utf-8") or "{}")
            h = str(data.get("hash") or "").strip()
            if not h:
                return self._json({"ok": False, "error": "empty_hash"}, 400)
            return self._json({"ok": True, "token": make_token(h, KEY_PATH)})
        except Exception as e:  # noqa: BLE001
            return self._json({"ok": False, "error": f"{type(e).__name__}: {e}"}, 500)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="127.0.0.1", help="局域网部署填 0.0.0.0")
    ap.add_argument("--port", type=int, default=8788)
    ap.add_argument("--tls", action="store_true", help="启用自签 TLS")
    a = ap.parse_args()
    srv = ThreadingHTTPServer((a.host, a.port), Handler)
    scheme = "http"
    if a.tls:
        sys.path.insert(0, str(ROOT / "dgtf_engine"))
        from dgtf_v2.tsa_tls import server_context
        srv.socket = server_context().wrap_socket(srv.socket, server_side=True)
        scheme = "https"
    print(f"DGTF LAN TSA on {scheme}://{a.host}:{a.port}")
    print(f"key: {KEY_PATH}")
    print("only timestamp hashes; no artifact content is sent")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()


if __name__ == "__main__":
    main()
