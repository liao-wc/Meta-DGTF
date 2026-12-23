# -*- coding: utf-8 -*-
"""V2.4.12 → V2.4.13：packed 增 llm_served 留痕（模型/端点/是否本地）。

跑批产物自证「这次跑用的哪个模型、哪个端点、是否本地」——否则
「本地 35B 就位」无法从产物本身审计（SERVED_SEEN 之前只进日志）。

纯 CRLF 往返，绝不 write_text()。跑法：python scripts/_mk_v2413_served_block.py
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ENG = ROOT / "dgtf_engine" / "dgtf_v2" / "engine"
SRC = ENG / "Meta-DGTF-V2.4.12.py"
DST = ENG / "Meta-DGTF-V2.4.13.py"

A_HELPER = '''def _auto_local_modes(cfg, explicit=()) -> List[str]:
'''
B_HELPER = '''def _llm_served_block(llm, config) -> dict:
    """跑批产物自证「这次跑用的哪个模型、哪个端点、是否本地」（V2.4.13）。

    ★ SERVED_SEEN（fix-111）此前只进日志末尾；packed 里没有任何字段记录
      模型/端点 ⇒ 「本地 35B 就位」无法从产物本身审计。本块补齐：
      models = 实际服务过本跑的模型集合（含别名漂移后的真实服务者）；
      endpoint / local = 配置端点与是否本机。
    """
    api = (config or {}).get("api") or {}
    return {
        "models": sorted(getattr(llm, "SERVED_SEEN", set()) or set()),
        "endpoint": str(api.get("base_url") or ""),
        "local": bool(getattr(llm, "_local_endpoint", False)),
    }


''' + A_HELPER
A_PACK = '''            # ★ [失败留痕] `json_mode` 解析失败次数（0 = 全跑都拿到结构化输出）
            "llm_bad_json": int(getattr(self.llm, "bad_json", 0) or 0),
'''
B_PACK = A_PACK + '''            # ★ [V2.4.13] 模型/端点留痕：产物自证「这次跑用的哪个模型/端点」。
            "llm_served": _llm_served_block(self.llm, self.config),
'''

EDITS = [
    ("Meta-DGTF-道生三阶模型 · V2.4.12", "Meta-DGTF-道生三阶模型 · V2.4.13", 1, "docstring 标题"),
    ('__version__ = "2.4.12"', '__version__ = "2.4.13"', 1, "__version__"),
    (A_HELPER, B_HELPER, 1, "注入 _llm_served_block"),
    (A_PACK, B_PACK, 1, "_pack_result 接线 llm_served"),
]


def main():
    raw = SRC.read_bytes()
    assert raw.count(b"\r\n") == raw.count(b"\n"), "V2.4.12 不是纯 CRLF"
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
    assert chk.count(b"\r\n") == chk.count(b"\n") and b"\r\r\n" not in chk
    assert b'__version__ = "2.4.13"' in chk
    print("写出 %s：%d -> %d 字节" % (DST.name, len(raw), len(chk)))


if __name__ == "__main__":
    main()
