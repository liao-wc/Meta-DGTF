# -*- coding: utf-8 -*-
"""LodeDB GPU 检索 sidecar（给 App 的 stdlib 进程用，2026-11-28）

为什么需要它：
  App 的 server 跑在系统 Python 3.13（纯标准库 + yaml），不装 torch/lodedb；
  而 hybrid 链路的 RAG 要求 LodeDB 的 **cuda** 嵌入。把 LodeDB 放在本机
  LLM 环境（local_model/envs/dgtf_llm_env）里做成 127.0.0.1:8774 的只读
  sidecar，App 侧只发 HTTP，不引入 torch。

接口：
  GET  /health              → {ok, gpu_ok, effective_device, path, model}
  POST /search {query,k}    → {ok, gpu_ok, hits:[{id,score,text}]}
  POST /add    {text}       → {ok, id}（仅本机；用于灌证据）
  GET  /stats               → {ok, n_added}

红线：
  - 默认只绑 127.0.0.1；不对外网开放。
  - 嵌入不是 cuda ⇒ /search 返回 503（不拿 CPU 结果冒充 GPU 语义）。
  - 不生成答案、不写 outputs；只做检索。
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
LOCK = threading.Lock()
STATE = {"db": None, "device": "", "gpu_ok": False, "path": "", "model": "",
         "allow_cpu": False, "started": time.time(), "n_added": 0}


def _json(handler: BaseHTTPRequestHandler, code: int, obj: dict) -> None:
    raw = json.dumps(obj, ensure_ascii=False).encode("utf-8")
    handler.send_response(code)
    handler.send_header("Content-Type", "application/json; charset=utf-8")
    handler.send_header("Content-Length", str(len(raw)))
    handler.end_headers()
    handler.wfile.write(raw)


def _body(handler: BaseHTTPRequestHandler) -> dict:
    try:
        n = int(handler.headers.get("Content-Length") or 0)
        raw = handler.rfile.read(n) if n else b"{}"
        data = json.loads(raw.decode("utf-8", "replace") or "{}")
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        sys.stdout.write("%s %s\n" % (time.strftime("%H:%M:%S"), fmt % args))
        sys.stdout.flush()

    def do_GET(self):
        if self.path.startswith("/health"):
            return _json(self, 200, {
                "ok": STATE["db"] is not None, "gpu_ok": STATE["gpu_ok"],
                "effective_device": STATE["device"], "path": STATE["path"],
                "model": STATE["model"], "allow_cpu": STATE["allow_cpu"],
                "uptime_s": round(time.time() - STATE["started"], 1)})
        if self.path.startswith("/stats"):
            return _json(self, 200, {"ok": True, "n_added": STATE["n_added"],
                                     "device": STATE["device"]})
        return _json(self, 404, {"ok": False, "error": "not_found"})

    def do_POST(self):
        if self.path.startswith("/search"):
            data = _body(self)
            q = str(data.get("query") or "").strip()
            try:
                k = max(1, min(20, int(data.get("k") or 3)))
            except Exception:
                k = 3
            if not q:
                return _json(self, 400, {"ok": False, "error": "query_required"})
            if STATE["db"] is None:
                return _json(self, 503, {"ok": False,
                                         "error": "db_not_ready"})
            if not STATE["gpu_ok"] and not STATE["allow_cpu"]:
                return _json(self, 503, {
                    "ok": False, "error": "embedding_not_cuda",
                    "effective_device": STATE["device"]})
            try:
                with LOCK:
                    hits = STATE["db"].search(q[:500], k=k) or []
                    rows = []
                    for h in hits:
                        try:
                            doc = STATE["db"].get(getattr(h, "id", "")) or ""
                        except Exception:
                            doc = ""
                        doc = str(doc).strip()
                        if not doc:
                            continue
                        rows.append({"id": getattr(h, "id", ""),
                                     "score": getattr(h, "score", None),
                                     "text": doc[:1200]})
                return _json(self, 200, {"ok": True, "gpu_ok": STATE["gpu_ok"],
                                         "query": q, "hits": rows})
            except Exception as exc:  # noqa: BLE001
                return _json(self, 500, {"ok": False,
                                         "error": type(exc).__name__ + ": "
                                                  + str(exc)[:200]})
        if self.path.startswith("/add"):
            data = _body(self)
            text = str(data.get("text") or "").strip()
            if not text:
                return _json(self, 400, {"ok": False, "error": "text_required"})
            if STATE["db"] is None:
                return _json(self, 503, {"ok": False,
                                         "error": "db_not_ready"})
            try:
                with LOCK:
                    STATE["db"].add(text[:8000])
                    STATE["n_added"] += 1
                return _json(self, 200, {"ok": True,
                                         "n_added": STATE["n_added"]})
            except Exception as exc:  # noqa: BLE001
                return _json(self, 500, {"ok": False,
                                         "error": type(exc).__name__ + ": "
                                                  + str(exc)[:200]})
        return _json(self, 404, {"ok": False, "error": "not_found"})


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="LodeDB GPU retrieval sidecar")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8774)
    ap.add_argument("--path", default=os.getenv(
        "DGTF_HYBRID_LODEDb_PATH", str(ROOT / "dgtf_memory"
                                       / "hybrid_knowledge")))
    ap.add_argument("--model", default="minilm")
    ap.add_argument("--allow-cpu", action="store_true",
                    help="允许 CPU 嵌入（默认拒绝，避免拿 CPU 冒充 GPU）")
    args = ap.parse_args(argv)

    from lodedb import LodeDB
    p = Path(args.path)
    p.parent.mkdir(parents=True, exist_ok=True)
    db = LodeDB(str(p), model=args.model)
    dev = str(db.embedding_resolution.effective_device)
    STATE.update({"db": db, "device": dev, "gpu_ok": dev == "cuda",
                  "path": str(p), "model": args.model,
                  "allow_cpu": bool(args.allow_cpu)})
    print(json.dumps({"event": "lodedb_sidecar_ready", "device": dev,
                      "gpu_ok": STATE["gpu_ok"], "path": str(p),
                      "port": args.port}, ensure_ascii=False), flush=True)
    if not STATE["gpu_ok"] and not args.allow_cpu:
        print("WARN: embedding device is not cuda; /search will return 503",
              flush=True)
    srv = ThreadingHTTPServer((args.host, args.port), Handler)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        try:
            db.close()
        except Exception:
            pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
