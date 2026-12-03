# -*- coding: utf-8 -*-
"""判据：App(无 torch) 走 LodeDB sidecar 的检索桥。

S1 sidecar /search 正常 → items 形状与 source=lodedb_bridge
S2 sidecar gpu_ok=false → 空（不拿 CPU 冒充）
S3 sidecar 500 / 不可达 → 空（不静默回退到假证据）
S4 非 hybrid 模式 → 直接空，连 sidecar 都不打
S5 自带变异体：把 gpu_ok 改成 true 但 text 为空 → 空（命中≠有内容）
"""
from __future__ import annotations

import json
import os
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

FAILS = []
STATE = {"mode": "ok", "hits": [{"id": "doc-1", "score": 0.9,
                                  "text": "引擎最新版本是 V2.4.5"}],
         "calls": 0}


def check(cond, label):
    if not cond:
        FAILS.append(label)


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code, obj):
        raw = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        self._send(200, {"ok": True, "gpu_ok": STATE["mode"] != "cpu",
                         "effective_device": "cuda" if STATE["mode"] != "cpu"
                         else "cpu"})

    def do_POST(self):
        STATE["calls"] += 1
        n = int(self.headers.get("Content-Length") or 0)
        _ = self.rfile.read(n)
        if STATE["mode"] == "error":
            return self._send(500, {"ok": False, "error": "boom"})
        if STATE["mode"] == "cpu":
            return self._send(200, {"ok": True, "gpu_ok": False, "hits": []})
        if STATE["mode"] == "emptytext":
            return self._send(200, {"ok": True, "gpu_ok": True,
                                    "hits": [{"id": "x", "score": 1.0,
                                              "text": ""}]})
        return self._send(200, {"ok": True, "gpu_ok": True,
                                "hits": STATE["hits"]})


def main() -> int:
    from dgtf_engine.sa.arch import retrieval
    srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    url = "http://127.0.0.1:%d" % srv.server_address[1]
    old = {k: os.environ.get(k) for k in
           ("DGTF_LOCAL_CHAIN", "DGTF_HYBRID_RETRIEVAL_URL",
            "DGTF_HYBRID_RETRIEVAL_REMOTE")}
    try:
        os.environ["DGTF_LOCAL_CHAIN"] = "hybrid"
        os.environ["DGTF_HYBRID_RETRIEVAL_URL"] = url
        os.environ["DGTF_HYBRID_RETRIEVAL_REMOTE"] = "1"
        rows = retrieval._lodedb_knowledge("引擎版本", 2)
        check(len(rows) == 1, "S1_hit")
        check(rows and rows[0].get("source") == "lodedb_bridge", "S1_source")
        check("V2.4.5" in rows[0].get("claim", ""), "S1_text")

        STATE["mode"] = "cpu"
        check(retrieval._lodedb_knowledge("引擎版本", 2) == [], "S2_cpu_rejected")
        STATE["mode"] = "error"
        check(retrieval._lodedb_knowledge("引擎版本", 2) == [], "S3_error_empty")
        STATE["mode"] = "emptytext"
        check(retrieval._lodedb_knowledge("引擎版本", 2) == [], "S5_empty_text")

        STATE["mode"] = "ok"
        os.environ["DGTF_LOCAL_CHAIN"] = "legacy"
        before = STATE["calls"]
        check(retrieval._lodedb_knowledge("引擎版本", 2) == [], "S4_legacy_empty")
        check(STATE["calls"] == before, "S4_no_call")
    finally:
        srv.shutdown()
        for k, v in old.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
    if FAILS:
        print("FAIL:", ",".join(FAILS))
        return 1
    print("PASS: LodeDB sidecar 桥（正常/CPU拒绝/错误/legacy不调用/空文本）全部通过")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
