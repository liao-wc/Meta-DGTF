# -*- coding: utf-8 -*-
"""V2.4.9 → V2.4.10：本地端点主链显式关思考（chat_template_kwargs）。

本地 qwen3.6-35b 默认开思考；llama-server 不认 DeepSeek 式 `thinking` 参数，
引擎 thinking=off 时本地仍在思考（实测同请求 11.8s vs 1.7s）。本版在 LLM 层
对本地端点统一传 chat_template_kwargs.enable_thinking，与引擎 thinking 档一致。

纯 CRLF 往返，绝不 write_text()。跑法：python scripts/_mk_v2410_local_thinking.py
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ENG = ROOT / "dgtf_engine" / "dgtf_v2" / "engine"
SRC = ENG / "Meta-DGTF-V2.4.9.py"
DST = ENG / "Meta-DGTF-V2.4.10.py"

A_INIT = '''        self.client = openai.OpenAI(
            api_key=key,
            base_url=api_cfg.get("base_url", "http://127.0.0.1:8080/v1"),
            timeout=api_cfg.get("timeout", 240),
        )
'''
B_INIT = '''        self.client = openai.OpenAI(
            api_key=key,
            base_url=api_cfg.get("base_url", "http://127.0.0.1:8080/v1"),
            timeout=api_cfg.get("timeout", 240),
        )
        # ★ [V2.4.10] 本地端点标记：本地 qwen3.6 默认开思考（llama-server 不认
        #   DeepSeek 式 `thinking` 参数），需显式 chat_template_kwargs 开关。
        try:
            self._local_endpoint = bool(_is_local_llm_endpoint(config))
        except Exception:  # noqa: BLE001
            self._local_endpoint = False
'''

A_JSON = '''        # ★ [V2.2.16] JSON 期望显式声明（与 stage 同一条通道）：本地 shim 读它
        #   做「首 token 只允许 { 开头 + 闭合即停」；云端忽略未知字段 ⇒ 零影响。
        if json_mode:
            _eb = dict(kwargs.get("extra_body") or {})
            _eb["json_mode"] = True
            kwargs["extra_body"] = _eb
'''
B_JSON = A_JSON + '''        # ★ [V2.4.10] 本地 qwen3.6-35b 默认开思考（实测同请求不关 11.8s /
        #   关 1.7s）；本地端点统一显式传 chat_template_kwargs.enable_thinking，
        #   与引擎 thinking 档一致（is_thinking=False ⇒ enable_thinking=False）。
        if getattr(self, "_local_endpoint", False):
            _eb = dict(kwargs.get("extra_body") or {})
            _eb["chat_template_kwargs"] = {"enable_thinking": bool(is_thinking)}
            kwargs["extra_body"] = _eb
'''

EDITS = [
    ("Meta-DGTF-道生三阶模型 · V2.4.9", "Meta-DGTF-道生三阶模型 · V2.4.10", 1, "docstring 标题"),
    ('__version__ = "2.4.9"', '__version__ = "2.4.10"', 1, "__version__"),
    (A_INIT, B_INIT, 1, "LLM.__init__ local flag"),
    (A_JSON, B_JSON, 1, "LLM.call 本地 chat_template_kwargs"),
]


def main():
    raw = SRC.read_bytes()
    assert raw.count(b"\r\n") == raw.count(b"\n"), "V2.4.9 不是纯 CRLF"
    assert b"\r\r\n" not in raw
    t = raw.decode("utf-8").replace("\r\n", "\n")
    for old, new, want, what in EDITS:
        got = t.count(old)
        assert got == want, "%s：命中 %d 次（要求 %d）" % (what, got, want)
        t = t.replace(old, new)
        print("  ok  %-26s 命中 %d" % (what, want))
    out = t.replace("\n", "\r\n").encode("utf-8")
    DST.write_bytes(out)
    chk = DST.read_bytes()
    assert chk.count(b"\r\n") == chk.count(b"\n")
    assert b"\r\r\n" not in chk
    assert b'__version__ = "2.4.10"' in chk
    print("写出 %s：%d -> %d 字节" % (DST.name, len(raw), len(chk)))


if __name__ == "__main__":
    main()
