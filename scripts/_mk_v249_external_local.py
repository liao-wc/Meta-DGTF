# -*- coding: utf-8 -*-
"""V2.4.8 → V2.4.9：外部验证 AI 双评/guardian 兜底接入本地 LLM（配合
external_pipeline.py 的本地端点优先改动）。

只改版本号两处（docstring 标题 + __version__）+ 复制。
纯 CRLF 往返，绝不 write_text()。跑法：python scripts/_mk_v249_external_local.py
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ENG = ROOT / "dgtf_engine" / "dgtf_v2" / "engine"
SRC = ENG / "Meta-DGTF-V2.4.8.py"
DST = ENG / "Meta-DGTF-V2.4.9.py"

EDITS = [
    ("Meta-DGTF-道生三阶模型 · V2.4.8", "Meta-DGTF-道生三阶模型 · V2.4.9", 1, "docstring 标题"),
    ('__version__ = "2.4.8"', '__version__ = "2.4.9"', 1, "__version__"),
]


def main():
    raw = SRC.read_bytes()
    assert raw.count(b"\r\n") == raw.count(b"\n"), "V2.4.8 不是纯 CRLF"
    assert b"\r\r\n" not in raw
    t = raw.decode("utf-8").replace("\r\n", "\n")
    for old, new, want, what in EDITS:
        got = t.count(old)
        assert got == want, "%s：命中 %d 次（要求 %d）" % (what, got, want)
        t = t.replace(old, new)
        print("  ok  %-20s 命中 %d" % (what, want))
    out = t.replace("\n", "\r\n").encode("utf-8")
    DST.write_bytes(out)
    chk = DST.read_bytes()
    assert chk.count(b"\r\n") == chk.count(b"\n")
    assert b"\r\r\n" not in chk
    assert b'__version__ = "2.4.9"' in chk
    print("写出 %s：%d -> %d 字节" % (DST.name, len(raw), len(chk)))


if __name__ == "__main__":
    main()
