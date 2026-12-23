# -*- coding: utf-8 -*-
"""V2.4.10 → V2.4.11：本地端点 json_mode 用 json_schema 硬约束。

llama-server / Forge 忽略 response_format={"type":"json_object"}（实测仍答自然语言），
只有 response_format={"type":"json_schema", ...} 才做硬约束。本版把两处本地
json_mode 请求（LLM.call 主链 + _local_llm_openai_body 本地档）改 json_schema；
云端仍用 json_object。

纯 CRLF 往返，绝不 write_text()。跑法：python scripts/_mk_v2411_local_json_schema.py
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ENG = ROOT / "dgtf_engine" / "dgtf_v2" / "engine"
SRC = ENG / "Meta-DGTF-V2.4.10.py"
DST = ENG / "Meta-DGTF-V2.4.11.py"

A_CALL = '''        if not is_thinking:
            kwargs["temperature"] = temperature
            if json_mode:
                kwargs["response_format"] = {"type": "json_object"}
'''
B_CALL = '''        if not is_thinking:
            kwargs["temperature"] = temperature
            if json_mode:
                # ★ [V2.4.11] 本地 llama-server / Forge 忽略 json_object（实测仍答
                #   自然语言）；只有 json_schema 才做硬约束。云端仍用 json_object。
                if getattr(self, "_local_endpoint", False):
                    kwargs["response_format"] = {
                        "type": "json_schema",
                        "json_schema": {"name": "dgtf_json",
                                        "schema": {"type": "object"}}}
                else:
                    kwargs["response_format"] = {"type": "json_object"}
'''

A_BODY = '''    if p.get("json_mode"):
        b["response_format"] = {"type": "json_object"}
    return b
'''
B_BODY = '''    if p.get("json_mode"):
        # ★ [V2.4.11] 本地端点用 json_schema 硬约束（json_object 被忽略）。
        b["response_format"] = {"type": "json_schema",
                                "json_schema": {"name": "dgtf_local",
                                                "schema": {"type": "object"}}}
    return b
'''

EDITS = [
    ("Meta-DGTF-道生三阶模型 · V2.4.10", "Meta-DGTF-道生三阶模型 · V2.4.11", 1, "docstring 标题"),
    ('__version__ = "2.4.10"', '__version__ = "2.4.11"', 1, "__version__"),
    (A_CALL, B_CALL, 1, "LLM.call local json_schema"),
    (A_BODY, B_BODY, 1, "_local_llm_openai_body json_schema"),
]


def main():
    raw = SRC.read_bytes()
    assert raw.count(b"\r\n") == raw.count(b"\n"), "V2.4.10 不是纯 CRLF"
    assert b"\r\r\n" not in raw
    t = raw.decode("utf-8").replace("\r\n", "\n")
    for old, new, want, what in EDITS:
        got = t.count(old)
        assert got == want, "%s：命中 %d 次（要求 %d）" % (what, got, want)
        t = t.replace(old, new)
        print("  ok  %-30s 命中 %d" % (what, want))
    out = t.replace("\n", "\r\n").encode("utf-8")
    DST.write_bytes(out)
    chk = DST.read_bytes()
    assert chk.count(b"\r\n") == chk.count(b"\n")
    assert b"\r\r\n" not in chk
    assert b'__version__ = "2.4.11"' in chk
    print("写出 %s：%d -> %d 字节" % (DST.name, len(raw), len(chk)))


if __name__ == "__main__":
    main()
