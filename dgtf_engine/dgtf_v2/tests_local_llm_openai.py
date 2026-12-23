# -*- coding: utf-8 -*-
"""[V2.4.8] 引擎本地 LLM 端点 = qwen3.6-35b-a3b（OpenAI 兼容）判据。

覆盖：
  A. 默认配置：local_llm.url = 127.0.0.1:8080/v1，model = qwen3.6-35b-a3b；
  B. 协议判别：/v1 ⇒ OpenAI 兼容；/generate ⇒ 旧协议（兼容保留）；
  C. 请求/响应归一：messages/max_tokens/response_format/关思考；choices→text/usage；
  D. 真起 stub OpenAI 服务：_self_check 走 local、0 云调用、local_llm_errors=0。
"""
from __future__ import annotations

import http.server
import importlib.util
import json
import re
import sys
import threading
from pathlib import Path
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
ENG_DIR = HERE / "engine"
P, F = [], []


def ck(name, cond, info=""):
    (P if cond else F).append(name)
    print(("PASS " if cond else "FAIL ") + name
          + (" :: " + str(info) if info and not cond else ""))


def _highest():
    cands = list(ENG_DIR.glob("Meta-DGTF-V*.py"))

    def ver(p):
        m = re.search(r"V(\d+)\.(\d+)\.(\d+)", p.name)
        return tuple(int(x) for x in m.groups()) if m else (0, 0, 0)

    cands.sort(key=ver)
    return cands[-1]


ENGINE = _highest()
_spec = importlib.util.spec_from_file_location("dgtf_v248_local_openai", ENGINE)
ENG = importlib.util.module_from_spec(_spec)
sys.modules["dgtf_v248_local_openai"] = ENG
_spec.loader.exec_module(ENG)


def group_abc():
    # A. 默认配置
    oc = ENG.DEFAULT_CONFIG["output"]["local_llm"]
    ac = ENG.DEFAULT_CONFIG["api"]["local_llm"]
    ck("A1 output.local_llm 默认 8080/v1",
       oc.get("url") == "http://127.0.0.1:8080/v1", oc.get("url"))
    ck("A2 output.local_llm 默认 model=35B",
       oc.get("model") == "qwen3.6-35b-a3b", oc.get("model"))
    ck("A3 api.local_llm 默认 8080/v1 + 35B",
       ac.get("url") == "http://127.0.0.1:8080/v1"
       and ac.get("model") == "qwen3.6-35b-a3b",
       (ac.get("url"), ac.get("model")))
    _v = getattr(ENG, "__version__", "")
    _vok = False
    try:
        _vok = tuple(int(x) for x in str(_v).split(".")) >= (2, 4, 8)
    except Exception:
        _vok = False
    ck("A4 版本号 ≥ 2.4.8（本地 LLM 升级已并入最新引擎）", _vok, _v)

    # B. 协议判别
    ck("B1 /v1 ⇒ OpenAI 兼容",
       ENG._local_llm_openai_mode("http://127.0.0.1:8080/v1", {}) is True)
    ck("B2 /generate ⇒ 旧协议",
       ENG._local_llm_openai_mode("http://127.0.0.1:8772/generate", {}) is False)
    ck("B3 cfg.protocol=openai 强制走 OpenAI",
       ENG._local_llm_openai_mode("http://127.0.0.1:9/generate",
                                  {"protocol": "openai"}) is True)
    ck("B4 URL 归一：/v1 → /v1/chat/completions",
       ENG._local_llm_openai_url("http://127.0.0.1:8080/v1")
       == "http://127.0.0.1:8080/v1/chat/completions"
       and ENG._local_llm_openai_url(
           "http://127.0.0.1:8080/v1/chat/completions")
       == "http://127.0.0.1:8080/v1/chat/completions")

    # C. 请求/响应归一
    b = ENG._local_llm_openai_body({
        "messages": [{"role": "user", "content": "hi"}],
        "max_new_tokens": 64, "temperature": 0.0, "json_mode": True}, "")
    ck("C1 OpenAI body：model/max_tokens/response_format/关思考",
       b.get("model") == "qwen3.6-35b-a3b"
       and b.get("max_tokens") == 64
       and b.get("temperature") == 0.0
       and (b.get("response_format") or {}).get("type") == "json_schema"
       and "schema" in ((b.get("response_format") or {}).get("json_schema") or {})
       and (b.get("chat_template_kwargs") or {}).get("enable_thinking") is False
       and b.get("messages") == [{"role": "user", "content": "hi"}], b)
    r = ENG._local_llm_openai_result({
        "choices": [{"message": {"content": "{\"a\": 1}"}}],
        "usage": {"prompt_tokens": 3, "completion_tokens": 2}})
    ck("C2 OpenAI 响应归一 ok/text/usage",
       r.get("ok") is True and r.get("text") == "{\"a\": 1}"
       and r.get("prompt_tokens") == 3 and r.get("gen_tokens") == 2, r)


class _StubLLM:
    def __init__(self):
        self.calls = []

    def call(self, *a, **k):
        self.calls.append((a, k))
        return json.dumps({"suspicious_candidates": [], "suspicious_amps": [],
                           "ing_rephrased": False, "unsaid_is_escape": False})

    def parse_json(self, raw):
        try:
            return json.loads(raw)
        except Exception:
            return {}

    def record_local_call(self, *a, **k):
        return None


def _make_engine(mode="local", stub=None, local_url=None):
    eng = object.__new__(ENG.DGTF)
    eng.config = {"output": {"self_check": True, "self_check_mode": mode},
                  "api": {"thinking": {"stages": {}}}, "spiral": {}}
    eng.self_check_mode = mode
    eng.dual_judge_mode = "llm"
    eng.show_dual = False
    eng.verbose = False
    eng.entry = "0"
    eng.sp = {}
    eng.local_llm_cfg = {"url": local_url or "http://127.0.0.1:9/generate",
                         "model": "qwen3.6-35b-a3b",
                         "timeout": 2.0, "fallback": "llm",
                         "min_confidence": 0.6}
    eng.self_check_calls = {"llm_full": 0, "llm_narrow": 0,
                            "local": 0, "skipped": 0}
    eng.local_llm_errors = 0
    eng._local_llm_last_error = ""
    eng.use_self = False
    eng.self_memory = ""
    eng.phase = SimpleNamespace(view_focus="本层只看证据是否落地")
    eng.llm = stub or _StubLLM()
    return eng


def _make_view(mod):
    v = mod.View(entry="0")
    descs = ["夜间城乡温差被相对量掩盖，白天郊区升温也快",
             "城市储热在夜间释放，边界层稳定使浓度累积",
             "观测高度与站点代表性决定温差口径"]
    v.candidates = [
        {"desc": d, "kind": "concept", "source": "阴" if i % 2 else "阳",
         "attribute": "0" if i % 2 else "1", "position": "0",
         "why_position": "锚点指向该侧", "is_amp_candidate": False}
        for i, d in enumerate(descs)]
    v.collision = "。".join(descs) + "。另外，这一圈没有新发现，保持未生。"
    v.manifest = "## 一、已判定\n夜间城乡温差由站点口径决定。"
    v.amps = []
    v.threads = []
    v.quality_flags = []
    v.quality_verdict = ""
    v.upstream_texts = []
    v.rephrase_ratio = None
    v.undecidable_product = {}
    v.meta = []
    v.amp_calibration = {}
    v.both_quota = {}
    v._expanded_descs = list(descs)
    return v


def group_d():
    got_req = {}

    class _H(http.server.BaseHTTPRequestHandler):
        def do_POST(self):
            n = int(self.headers.get("Content-Length") or 0)
            got_req["path"] = self.path
            got_req["body"] = json.loads(self.rfile.read(n).decode("utf-8"))
            body = json.dumps({
                "choices": [{"message": {"content": json.dumps(
                    {"suspicious_candidates": [2], "suspicious_amps": [],
                     "ing_rephrased": False, "unsaid_is_escape": False,
                     "notes": "openai-local-ok"},
                    ensure_ascii=False)}}],
                "usage": {"prompt_tokens": 5, "completion_tokens": 3},
            }, ensure_ascii=False).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a):
            pass

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _H)
    th = threading.Thread(target=srv.serve_forever, daemon=True)
    th.start()
    try:
        stub = _StubLLM()
        url = "http://127.0.0.1:%d/v1" % srv.server_address[1]
        eng = _make_engine(mode="local", stub=stub, local_url=url)
        r = eng._self_check(_make_view(ENG))
        ck("D1 OpenAI 本地端点 ⇒ 采信本地判定且 0 云调用",
           len(stub.calls) == 0 and r.get("suspicious_candidates") == [2]
           and r.get("_mode") == "local" and eng.local_llm_errors == 0,
           (len(stub.calls), r.get("suspicious_candidates"),
            r.get("_mode"), eng.local_llm_errors))
        ck("D2 请求确实打 /v1/chat/completions 且带 model=35B",
           str(got_req.get("path") or "").endswith("/v1/chat/completions")
           and (got_req.get("body") or {}).get("model") == "qwen3.6-35b-a3b",
           (got_req.get("path"), (got_req.get("body") or {}).get("model")))
    finally:
        srv.shutdown()


def main():
    group_abc()
    group_d()
    print("PASS %d / FAIL %d" % (len(P), len(F)))
    return 0 if not F else 1


if __name__ == "__main__":
    sys.exit(main())
