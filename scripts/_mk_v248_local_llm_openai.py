# -*- coding: utf-8 -*-
"""V2.4.7 → V2.4.8：引擎本地 LLM 升级 qwen3.6-35b-a3b（OpenAI 兼容端点）。

- 本地档 local_llm 支持 OpenAI 兼容 /v1 端点（8080 llama-server），
  旧 /generate 协议保留（按 URL 形状判别）；
- 默认端点 8772/generate → 127.0.0.1:8080/v1，默认 model=qwen3.6-35b-a3b；
- 版本号两处（docstring 标题 + __version__）。

纯 CRLF 往返，绝不 write_text()。跑法：python scripts/_mk_v248_local_llm_openai.py
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ENG = ROOT / "dgtf_engine" / "dgtf_v2" / "engine"
SRC = ENG / "Meta-DGTF-V2.4.7.py"
DST = ENG / "Meta-DGTF-V2.4.8.py"

BASE = "http://127.0.0.1:8080/v1"
MODEL = "qwen3.6-35b-a3b"

HELPERS = '''def _local_llm_openai_mode(url, cfg=None) -> bool:
    """本地 LLM 端点是否为 OpenAI 兼容（llama-server /v1）而非 /generate 协议。

    V2.4.8 起引擎本地档默认走 8080 的 qwen3.6-35b-a3b（OpenAI 兼容）；
    旧 8772 /generate 协议保留兼容，按 URL 形状判别（也可 cfg.protocol=openai）。
    """
    if str((cfg or {}).get("protocol") or "").strip().lower() == "openai":
        return True
    u = str(url or "").strip().rstrip("/").lower()
    return ("/v1" in u) or u.endswith("/chat/completions")


def _local_llm_openai_url(url) -> str:
    u = str(url or "").strip().rstrip("/")
    if u.lower().endswith("/chat/completions"):
        return u
    return u + "/chat/completions"


def _local_llm_openai_body(payload: dict, model: str = "") -> dict:
    """把 /generate 形状的本地 payload 转成 OpenAI chat/completions 请求体。"""
    p = payload or {}
    b = {
        "model": str(model or p.get("model") or "qwen3.6-35b-a3b"),
        "messages": list(p.get("messages") or []),
        "max_tokens": int(p.get("max_new_tokens") or 160),
        "temperature": float(p.get("temperature") or 0.0),
        "stream": False,
        # qwen3.6 系默认开思考会吃满 max_tokens；本地判定只需短 JSON，显式关。
        "chat_template_kwargs": {"enable_thinking": False},
    }
    if p.get("json_mode"):
        b["response_format"] = {"type": "json_object"}
    return b


def _local_llm_openai_result(d: dict) -> dict:
    """把 OpenAI 兼容响应归一成 /generate 协议形状（ok/text/usage）。"""
    try:
        _msg = ((d.get("choices") or [{}])[0].get("message") or {})
        _text = str(_msg.get("content") or "")
    except Exception:  # noqa: BLE001
        _text = ""
    _u = (d.get("usage") or {}) if isinstance(d, dict) else {}
    return {"ok": True, "text": _text, "json": None, "confidence": None,
            "prompt_tokens": int(_u.get("prompt_tokens") or 0),
            "gen_tokens": int(_u.get("completion_tokens") or 0),
            "ms": 0}


'''

A_SC_POST = '''        try:
            req = _ur.Request(url, data=body,
                              headers={"Content-Type": "application/json"})
            with _ur.urlopen(req, timeout=timeout) as resp:
                code = int(getattr(resp, "status", 200) or 200)
                raw = resp.read().decode("utf-8", "replace")
            if code != 200:
                raise RuntimeError("HTTP %d" % code)
            payload = json.loads(raw)
            if not isinstance(payload, dict):
                raise RuntimeError("响应不是 JSON 对象")
            if payload.get("ok") is False:
                raise RuntimeError("ok=false")
'''
B_SC_POST = '''        try:
            _oai = _local_llm_openai_mode(url, cfg)
            _req_body = body
            _post_url = url
            if _oai:
                _req_body = json.dumps(_local_llm_openai_body(
                    json.loads(body.decode("utf-8")),
                    str(cfg.get("model") or "")),
                    ensure_ascii=False).encode("utf-8")
                _post_url = _local_llm_openai_url(url)
            req = _ur.Request(_post_url, data=_req_body,
                              headers={"Content-Type": "application/json"})
            with _ur.urlopen(req, timeout=timeout) as resp:
                code = int(getattr(resp, "status", 200) or 200)
                raw = resp.read().decode("utf-8", "replace")
            if code != 200:
                raise RuntimeError("HTTP %d" % code)
            payload = json.loads(raw)
            if not isinstance(payload, dict):
                raise RuntimeError("响应不是 JSON 对象")
            if _oai:
                payload = _local_llm_openai_result(payload)
            if payload.get("ok") is False:
                raise RuntimeError("ok=false")
'''

A_DJ_POST = '''            def _post_one(_payload: str, _url: str) -> dict:
                _req = _ur.Request(_url, data=_payload.encode("utf-8"),
                                   headers={"Content-Type": "application/json"})
                with _ur.urlopen(_req, timeout=timeout) as _resp:
                    _code = int(getattr(_resp, "status", 200) or 200)
                    _raw = _resp.read().decode("utf-8", "replace")
                if _code != 200:
                    raise RuntimeError("HTTP %d" % _code)
                _d = json.loads(_raw)
                if not isinstance(_d, dict) or _d.get("ok") is False:
                    raise RuntimeError("响应非法/ok=false")
                return _d
'''
B_DJ_POST = '''            def _post_one(_payload: str, _url: str) -> dict:
                _oai = _local_llm_openai_mode(_url, cfg)
                _data = _payload.encode("utf-8")
                _u2 = _url
                if _oai:
                    _data = json.dumps(_local_llm_openai_body(
                        json.loads(_payload), str(cfg.get("model") or "")),
                        ensure_ascii=False).encode("utf-8")
                    _u2 = _local_llm_openai_url(_url)
                _req = _ur.Request(_u2, data=_data,
                                   headers={"Content-Type": "application/json"})
                with _ur.urlopen(_req, timeout=timeout) as _resp:
                    _code = int(getattr(_resp, "status", 200) or 200)
                    _raw = _resp.read().decode("utf-8", "replace")
                if _code != 200:
                    raise RuntimeError("HTTP %d" % _code)
                _d = json.loads(_raw)
                if not isinstance(_d, dict):
                    raise RuntimeError("响应非法")
                if _oai:
                    _d = _local_llm_openai_result(_d)
                if _d.get("ok") is False:
                    raise RuntimeError("响应非法/ok=false")
                return _d
'''

A_CFG = '''        self.local_llm_cfg = {
            "url": str(_llm_loc.get("url")
                       or "http://127.0.0.1:8080/v1"),
            "timeout": float(_llm_loc.get("timeout") or 45.0),
'''
B_CFG = '''        self.local_llm_cfg = {
            "url": str(_llm_loc.get("url")
                       or "http://127.0.0.1:8080/v1"),
            "model": str(_llm_loc.get("model") or "qwen3.6-35b-a3b"),
            "timeout": float(_llm_loc.get("timeout") or 45.0),
'''

A_HELPER = "def _auto_local_modes(cfg, explicit=()) -> List[str]:\n"


def main():
    raw = SRC.read_bytes()
    assert raw.count(b"\r\n") == raw.count(b"\n"), "V2.4.7 不是纯 CRLF"
    assert b"\r\r\n" not in raw
    t = raw.decode("utf-8").replace("\r\n", "\n")

    edits = [
        ("Meta-DGTF-道生三阶模型 · V2.4.7", "Meta-DGTF-道生三阶模型 · V2.4.8", 1, "docstring 标题"),
        ('__version__ = "2.4.7"', '__version__ = "2.4.8"', 1, "__version__"),
        ('"http://127.0.0.1:8772/generate"', '"%s"' % BASE, 3, "local_llm 默认端点 x3"),
        (A_CFG, B_CFG, 1, "local_llm_cfg 加 model"),
        (A_HELPER, HELPERS + A_HELPER, 1, "注入 OpenAI 兼容 helper"),
        (A_SC_POST, B_SC_POST, 1, "self_check_local OpenAI 分支"),
        (A_DJ_POST, B_DJ_POST, 1, "dual_judge_local OpenAI 分支"),
    ]
    for old, new, want, what in edits:
        got = t.count(old)
        assert got == want, "%s：命中 %d 次（要求 %d）\n%s" % (what, got, want, old[:120])
        t = t.replace(old, new)
        print("  ok  %-30s 命中 %d" % (what, want))

    out = t.replace("\n", "\r\n").encode("utf-8")
    DST.write_bytes(out)
    chk = DST.read_bytes()
    assert chk.count(b"\r\n") == chk.count(b"\n"), "写出后不是纯 CRLF"
    assert b"\r\r\n" not in chk, "写出后出现 CRCRLF"
    s = chk.decode("utf-8")
    assert s.count('__version__ = "2.4.8"') == 1
    assert s.count('"http://127.0.0.1:8772/generate"') == 0
    assert "def _local_llm_openai_mode" in s
    print("\n写出 %s：%d -> %d 字节" % (DST.name, len(raw), len(chk)))


if __name__ == "__main__":
    main()
