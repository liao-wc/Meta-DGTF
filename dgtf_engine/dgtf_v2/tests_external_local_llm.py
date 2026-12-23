# -*- coding: utf-8 -*-
"""[V2.4.9] 外部验证（AI 双评 + guardian 兜底）本地 LLM 优先判据。

覆盖：
  A. _local_llm_target：默认读 dgtf_config 的本地 8080/35B；开关/覆盖行为；
  B. stub HTTP（OpenAI /v1/chat/completions）下 _ai_review 走本地并正确解析；
  C. stub HTTP 下 _guardian_model 走本地：status/self_eval 正确解析；
  D. 请求形状：response_format=json_schema、enable_thinking=false、提示含字段格式。
"""
from __future__ import annotations

import http.server
import json
import os
import sys
import threading
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

from dgtf_v2 import external_pipeline as ep  # noqa: E402

P, F = [], []


def ck(name, cond, info=""):
    (P if cond else F).append(name)
    print(("PASS " if cond else "FAIL ") + name
          + ((" :: " + str(info)) if info and not cond else ""))


class _Env:
    def __init__(self, **kw):
        self.kw = kw
        self.old = {}

    def __enter__(self):
        for k, v in self.kw.items():
            self.old[k] = os.environ.get(k)
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = str(v)
        return self

    def __exit__(self, *a):
        for k, v in self.old.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


def group_a():
    with _Env(DGTF_EXTERNAL_AI_LOCAL=None, DGTF_EXTERNAL_AI_BASE=None,
              DGTF_EXTERNAL_AI_MODEL=None, DGTF_EXTERNAL_AI_TIMEOUT=None):
        lt = ep._local_llm_target()
    ck("A1 默认读 dgtf_config → 本地 8080 + qwen3.6-35b-a3b",
       bool(lt) and str(lt.get("base", "")).endswith(":8080/v1")
       and lt.get("model") == "qwen3.6-35b-a3b", lt)
    with _Env(DGTF_EXTERNAL_AI_LOCAL="0"):
        ck("A2 DGTF_EXTERNAL_AI_LOCAL=0 → 关回云端",
           ep._local_llm_target() is None)
    with _Env(DGTF_EXTERNAL_AI_BASE="https://api.deepseek.com/v1",
              DGTF_EXTERNAL_AI_LOCAL=None):
        ck("A3 非本地 base 不启用本地", ep._local_llm_target() is None)
    with _Env(DGTF_EXTERNAL_AI_BASE="https://api.deepseek.com/v1",
              DGTF_EXTERNAL_AI_LOCAL="1"):
        t2 = ep._local_llm_target()
    ck("A4 显式 FORCE 允许非本地 base",
       bool(t2) and str(t2.get("base", "")).startswith("https://api.deepseek.com"), t2)


def group_bcd():
    got = []

    class _H(http.server.BaseHTTPRequestHandler):
        def do_POST(self):
            n = int(self.headers.get("Content-Length") or 0)
            req = json.loads(self.rfile.read(n).decode("utf-8"))
            got.append({"path": self.path, "body": req})
            _sys = ""
            try:
                _sys = str((req.get("messages") or [{}])[0].get("content") or "")
            except Exception:
                pass
            if "总守护" in _sys:
                content = json.dumps({"status": "pass", "reason": "stub-ok",
                                      "self_eval": {"label": "solved",
                                                    "reason": "stub-guardian"}},
                                     ensure_ascii=False)
            else:
                content = json.dumps({"label": "solved", "reason": "stub-review"},
                                     ensure_ascii=False)
            body = json.dumps({
                "choices": [{"message": {"content": content}}],
                "usage": {"prompt_tokens": 10, "completion_tokens": 5},
            }, ensure_ascii=False).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a):
            pass

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = "http://127.0.0.1:%d/v1" % srv.server_address[1]
    try:
        with _Env(DGTF_EXTERNAL_AI_BASE=base,
                  DGTF_EXTERNAL_AI_MODEL="qwen3.6-35b-a3b",
                  DGTF_EXTERNAL_AI_LOCAL="1"):
            dsh, qwen = ep._ai_review("1+1=?", "2")
        ck("B1 _ai_review 走本地：dsh.label=solved",
           dsh.get("label") == "solved", dsh)
        ck("B2 qwen 显式 fallback 标记（不冒充双评审）",
           qwen.get("label") == "solved"
           and qwen.get("fallback") == "local-single-model", qwen)
        rev = [g for g in got if "总守护" not in str(
            (g["body"].get("messages") or [{}])[0].get("content") or "")]
        rb = (rev[-1]["body"] if rev else {})
        ck("D1 评审请求：response_format=json_schema + 关思考 + 字段格式",
           bool(rev) and (rb.get("response_format") or {}).get("type")
           == "json_schema"
           and (rb.get("chat_template_kwargs") or {}).get("enable_thinking") is False
           and '"label"' in str((rb.get("messages") or [{}, {}])[-1].get("content") or ""),
           rb.get("response_format"))

        with _Env(DGTF_EXTERNAL_AI_BASE=base,
                  DGTF_EXTERNAL_AI_MODEL="qwen3.6-35b-a3b",
                  DGTF_EXTERNAL_AI_LOCAL="1"):
            g = ep._guardian_model("1+1=?", "2", {"deterministic": {},
                                                   "ai": {}, "benchmark": {}})
        ck("C1 _guardian_model 走本地：status=pass + self_eval.label=solved",
           g.get("status") == "pass"
           and (g.get("self_eval") or {}).get("label") == "solved", g)
        gd = [x for x in got if "总守护" in str(
            (x["body"].get("messages") or [{}])[0].get("content") or "")]
        gb = (gd[-1]["body"] if gd else {})
        ck("D2 guardian 请求：json_schema + 关思考 + 字段格式",
           bool(gd) and (gb.get("response_format") or {}).get("type")
           == "json_schema"
           and (gb.get("chat_template_kwargs") or {}).get("enable_thinking") is False
           and '"self_eval"' in str((gb.get("messages") or [{}, {}])[-1].get("content") or ""),
           gb.get("response_format"))
    finally:
        srv.shutdown()


def main():
    group_a()
    group_bcd()
    print("PASS %d / FAIL %d" % (len(P), len(F)))
    return 0 if not F else 1


if __name__ == "__main__":
    sys.exit(main())
