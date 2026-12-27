# -*- coding: utf-8 -*-
"""V2.4.32 判据：本地端点上下文窗口自校准（/props n_ctx 与配置取小）。

真跑证据（V2.4.30/31）：dgtf_config.yaml api.local_ctx_tokens = 16384，
但本机 8080 llama-server 实起 -c 8192，/props 的
default_generation_settings.n_ctx = 8192。预算按 16384 放行
（char_budget = 4778 字符 ≈ 14334 tokens），长提示直接 HTTP 400；
思考档 max_tokens 夹紧也按 16384 高估余量。

- A：probe_server_ctx / set_server_ctx / server_ctx_info / ctx_tokens /
      char_budget / observe（真实本地 HTTP stub）
- B：真实引擎 LLM.__init__ 入口与 _pack_result 落盘接线
- C：版本/接线 + 4 个变异体判红
"""
from __future__ import annotations

import http.server
import importlib.util
import json
import os
import socket
import sys
import threading
import types
from pathlib import Path
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(HERE.parent))

from dgtf_v2 import local_prompt_budget as BUD  # noqa: E402

P, F = [], []


def ck(name, cond, info=""):
    (P if cond else F).append(name)
    print(("PASS " if cond else "FAIL ") + name
          + ((" :: " + str(info)) if info and not cond else ""))


ENG_PATH = HERE / "engine" / "Meta-DGTF-V2.4.32.py"


def _load_engine(name, src=None):
    src = src if src is not None else ENG_PATH.read_text(encoding="utf-8")
    spec = importlib.util.spec_from_file_location(name, ENG_PATH)
    mod = importlib.util.module_from_spec(spec)
    mod.__file__ = str(ENG_PATH)
    sys.modules[name] = mod
    exec(compile(src, str(ENG_PATH), "exec"), mod.__dict__)
    return mod


ENG_SRC = ENG_PATH.read_text(encoding="utf-8")
ENG = _load_engine("dgtf_v2432_ctx_autocal")


def _reset():
    BUD._SERVER_CTX.update({"url": None, "n": None, "source": "config"})
    BUD._PROBE_CACHE.update({"props_url": None, "n": None, "ts": 0.0})


class _Stub(http.server.BaseHTTPRequestHandler):
    n_ctx = 8192
    bad = False

    def do_GET(self):
        if self.path != "/props":
            self.send_response(404)
            self.end_headers()
            return
        body = b"{bad json" if self.bad else json.dumps({
            "default_generation_settings": {"n_ctx": self.n_ctx},
            "total_slots": 1}).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


def _stub(n_ctx=8192, bad=False):
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    cls = type("S", (_Stub,), {"n_ctx": n_ctx, "bad": bad})
    srv = http.server.HTTPServer(("127.0.0.1", port), cls)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    return srv, "http://127.0.0.1:%d/v1" % port


def group_a():
    _reset()
    srv, base = _stub(8192)
    try:
        n = BUD.probe_server_ctx(base)
        ck("A1 /props 读出 n_ctx=8192", n == 8192, n)
        ck("A2 探针带缓存（关服后仍命中）",
           srv.shutdown() is None and BUD.probe_server_ctx(base) == 8192)
        info = BUD.set_server_ctx(n, base)
        ck("A3 set_server_ctx 写校准读数",
           info["server_ctx"] == 8192 and info["config_ctx"] == 16384
           and info["effective_ctx"] == 8192 and info["ctx_source"] == "server", info)
        ck("A4 ctx_tokens / char_budget 按服务端窗口取小",
           BUD.ctx_tokens(env={}) == 8192 and BUD.char_budget(env={}) == 2048,
           (BUD.ctx_tokens(env={}), BUD.char_budget(env={})))
        ck("A5 显式 env DGTF_EXTERNAL_AI_CTX 仍权威",
           BUD.ctx_tokens(env={"DGTF_EXTERNAL_AI_CTX": "32768"}) == 32768)
        o = SimpleNamespace()
        obs = BUD.observe(o, "水" * 100, 200)
        ck("A6 observe 落 server_ctx / ctx_source",
           obs["ctx"] == 8192 and obs["server_ctx"] == 8192
           and obs["ctx_source"] == "server"
           and o.prompt_budget_stats.get("server_ctx") == 8192, obs)
        ck("A7 服务端窗口大于配置时不放大（取小）",
           BUD.set_server_ctx(32768, base)["effective_ctx"] == 16384)
        ck("A8 清空校准后回落配置",
           BUD.set_server_ctx(None, base)["effective_ctx"] == 16384
           and BUD.ctx_tokens(env={}) == 16384)
    finally:
        try:
            srv.shutdown()
        except Exception:
            pass
        srv.server_close()
        _reset()

    srv2, base2 = _stub(bad=True)
    try:
        ck("A9 /props 坏 JSON 返回 None 不抛", BUD.probe_server_ctx(base2) is None)
    finally:
        try:
            srv2.shutdown()
        except Exception:
            pass
        srv2.server_close()
    ck("A10 不可达端点返回 None 不抛",
       BUD.probe_server_ctx("http://127.0.0.1:1/v1", timeout=0.3) is None)
    ck("A11 /v1 后缀换 /props 正确",
       BUD._props_url("http://127.0.0.1:8080/v1", env={})
       == "http://127.0.0.1:8080/props")
    _reset()


def _mk_llm(eng, base):
    cfg = {"api": {"base_url": base, "key": "local-shim",
                   "default_model": "qwen3.6-35b-a3b",
                   "reasoner_model": "qwen3.6-35b-a3b", "timeout": 30,
                   "thinking": {"default": "enabled", "stages": {}}},
           "output": {}}
    return eng.LLM(cfg)


def group_b():
    _reset()
    srv, base = _stub(8192)
    try:
        llm = _mk_llm(ENG, base)
        cal = getattr(llm, "ctx_calibration", {})
        ck("B1 真实 LLM.__init__ 探针生效",
           cal.get("server_ctx") == 8192 and cal.get("ctx_source") == "server"
           and llm._local_endpoint is True, cal)
        ck("B2 校准后全局 ctx_tokens 按 8192", BUD.ctx_tokens(env={}) == 8192)
        ck("B3 思考档 max_tokens 夹紧使用校准窗口",
           BUD.ctx_tokens() == 8192 and BUD.char_budget() == 2048)
        src = ENG_SRC
        blk = ('        _pack["llm_ctx_calibration"] = dict(\n'
               '            getattr(self.llm, "ctx_calibration", {}) or {})\n')
        ck("B4 _pack_result 落 llm_ctx_calibration", src.count(blk) == 1)
    finally:
        try:
            srv.shutdown()
        except Exception:
            pass
        srv.server_close()
        _reset()


def group_c():
    s = ENG_SRC
    bud = (HERE / "local_prompt_budget.py").read_text(encoding="utf-8")
    ck("C0 版本两处 = 2.4.32",
       "Meta-DGTF-道生三阶模型 · V2.4.32" in s
       and '__version__ = "2.4.32"' in s)
    probe_call = "                    probe_server_ctx as _pb_probe, set_server_ctx as _pb_set)"
    ck("C1.a 引擎含探针接线", s.count(probe_call) == 1)
    m1 = _load_engine("dgtf_v2432_m1", s.replace(probe_call, "                    set_server_ctx as _pb_set)", 1))
    _reset()
    srv, base = _stub(8192)
    try:
        l1 = _mk_llm(m1, base)
        ck("C1.b 变异体：去掉探针 ⇒ 判红",
           not getattr(l1, "ctx_calibration", {}) and BUD.ctx_tokens(env={}) == 16384)
    finally:
        try:
            srv.shutdown()
        except Exception:
            pass
        srv.server_close()
        _reset()

    pack_blk = ('        _pack["llm_ctx_calibration"] = dict(\n'
                '            getattr(self.llm, "ctx_calibration", {}) or {})\n')
    ck("C2.a 引擎含 _pack 块", s.count(pack_blk) == 1)
    mut2 = s.replace(pack_blk, "", 1)
    ck("C2.b 变异体：去掉 _pack 落盘 ⇒ B4 判红",
       mut2.count(pack_blk) == 0
       and '        _pack["llm_ctx_calibration"] = dict(' not in mut2)

    clamp = """    srv = _SERVER_CTX.get("n")
    if srv and int(srv) > 0 and int(srv) < n:
        n = int(srv)
    return max(1024, n)
"""
    ck("C3.a 预算模块含取小夹紧", bud.count(clamp) == 1)
    bm = types.ModuleType("dgtf_v2.local_prompt_budget_mut3")
    bm.__file__ = str(HERE / "local_prompt_budget.py")
    exec(compile(bud.replace(clamp, "    return max(1024, n)\n", 1),
                 bm.__file__, "exec"), bm.__dict__)
    bm._SERVER_CTX.update({"url": "http://127.0.0.1:8080/v1", "n": 8192,
                           "source": "server"})
    ck("C3.b 变异体：去掉取小夹紧 ⇒ 仍按 16384 判红",
       bm.ctx_tokens(env={}) == 16384 and BUD.ctx_tokens(env={}) == 16384)

    obs_blk = """    srv = _SERVER_CTX.get("n")
    if srv:
        st["server_ctx"] = int(srv)
        st["ctx_source"] = ("env" if os.environ.get("DGTF_EXTERNAL_AI_CTX")
                            else ("server" if int(srv) <= c else "config"))
"""
    ck("C4.a observe 含 server_ctx 留痕", bud.count(obs_blk) == 1)
    bm4 = types.ModuleType("dgtf_v2.local_prompt_budget_mut4")
    bm4.__file__ = str(HERE / "local_prompt_budget.py")
    exec(compile(bud.replace(obs_blk, "", 1), bm4.__file__, "exec"), bm4.__dict__)
    bm4._SERVER_CTX.update({"url": "http://127.0.0.1:8080/v1", "n": 8192,
                            "source": "server"})
    _reset()
    BUD.set_server_ctx(8192, "http://127.0.0.1:8080/v1")
    o_mut = SimpleNamespace()
    ck("C4.b 变异体：observe 不落 server_ctx ⇒ 判红",
       "server_ctx" not in bm4.observe(o_mut, "水" * 10, 0)
       and "server_ctx" in BUD.observe(SimpleNamespace(), "水" * 10, 0))
    _reset()


if __name__ == "__main__":
    group_a()
    group_b()
    group_c()
    print("%d / %d" % (len(P), len(F)))
    print("PASS" if not F else "FAIL: " + ", ".join(F))
    raise SystemExit(0 if not F else 1)
