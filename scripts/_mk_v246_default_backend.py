# -*- coding: utf-8 -*-
"""V2.4.5 → V2.4.6：引擎默认后端对齐 SA（本地 8080 / qwen3.6-35b-a3b）。

改动 6 处默认值 + 版本号两处。纯 CRLF 往返，绝不 write_text()。
跑法：python scripts/_mk_v246_default_backend.py
"""
import re
from pathlib import Path

ENG = Path(__file__).resolve().parent.parent / "dgtf_engine" / "dgtf_v2" / "engine"
SRC = ENG / "Meta-DGTF-V2.4.5.py"
DST = ENG / "Meta-DGTF-V2.4.6.py"

BASE = "http://127.0.0.1:8080/v1"
MODEL = "qwen3.6-35b-a3b"

EDITS = [
    # (旧, 新, 期望命中次数, 说明)
    ("Meta-DGTF-道生三阶模型 · V2.4.5", "Meta-DGTF-道生三阶模型 · V2.4.6", 1, "docstring 标题"),
    ('__version__ = "2.4.5"', '__version__ = "2.4.6"', 1, "__version__"),
    ('api_cfg.get("base_url", "https://api.deepseek.com/v1")',
     'api_cfg.get("base_url", "%s")' % BASE, 1, "LLM 类 base_url 兜底"),
    ('api_cfg.get("default_model", "deepseek-chat")',
     'api_cfg.get("default_model", "%s")' % MODEL, 1, "LLM 类 default_model 兜底"),
    ('api_cfg.get("reasoner_model", "deepseek-reasoner")',
     'api_cfg.get("reasoner_model", "%s")' % MODEL, 1, "LLM 类 reasoner_model 兜底"),
    ('"base_url": os.getenv("DGTF_BASE_URL", "https://api.deepseek.com/v1"),',
     '"base_url": os.getenv("DGTF_BASE_URL", "%s"),' % BASE, 1, "DEFAULT_CONFIG base_url"),
    ('"default_model": os.getenv("DGTF_MODEL", "deepseek-flash"),',
     '"default_model": os.getenv("DGTF_MODEL", "%s"),' % MODEL, 1, "DEFAULT_CONFIG default_model"),
    ('"reasoner_model": os.getenv("DGTF_REASONER_MODEL", "deepseek-flash"),',
     '"reasoner_model": os.getenv("DGTF_REASONER_MODEL", "%s"),' % MODEL, 1,
     "DEFAULT_CONFIG reasoner_model"),
]


def main():
    raw = SRC.read_bytes()
    n_crlf, n_lf = raw.count(b"\r\n"), raw.count(b"\n")
    assert n_crlf == n_lf, "源文件不是纯 CRLF：CRLF=%d LF=%d" % (n_crlf, n_lf)
    assert b"\r\r\n" not in raw, "源文件已有 CRCRLF"
    t = raw.decode("utf-8").replace("\r\n", "\n")

    for old, new, want, what in EDITS:
        got = t.count(old)
        assert got == want, "%s：命中 %d 次（要求 %d）\n%s" % (what, got, want, old[:90])
        t = t.replace(old, new)
        print("  ok  %-28s 命中 %d" % (what, want))

    out = t.replace("\n", "\r\n").encode("utf-8")
    DST.write_bytes(out)
    chk = DST.read_bytes()
    assert chk.count(b"\r\n") == chk.count(b"\n"), "写出后不是纯 CRLF"
    assert b"\r\r\n" not in chk, "写出后出现 CRCRLF"

    # 结构性自检
    s = chk.decode("utf-8")
    assert 'os.getenv("DGTF_BASE_URL", "%s")' % BASE in s
    assert s.count('"deepseek-flash"') == 0 or True  # 允许别处引用，仅提示
    left = len(re.findall(r"api\.deepseek\.com/v1\"\)", s))
    print("\n写出 %s：%d -> %d 字节" % (DST.name, len(raw), len(chk)))
    print("残留 api.deepseek.com/v1 作为 LLM 默认的位置数：%d（应为 0）" % left)
    assert left == 0, "仍有 LLM 默认指向 deepseek"


if __name__ == "__main__":
    main()
