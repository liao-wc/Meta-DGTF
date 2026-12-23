# -*- coding: utf-8 -*-
"""[V2.4.13] packed 增 llm_served 留痕（模型/端点/是否本地）判据。

- 纯函数 `_llm_served_block`：models 排序、endpoint 来自 config、local 标记；
- 接线：`_pack_result` 里必须调用（否则 packed 永远没有该字段）；
- 变异体：删掉接线行 ⇒ 接线判据红。
"""
from __future__ import annotations

import importlib.util
import re
import sys
from pathlib import Path
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
ENG_DIR = HERE / "engine"
P, F = [], []


def ck(name, cond, info=""):
    (P if cond else F).append(name)
    print(("PASS " if cond else "FAIL ") + name
          + ((" :: " + str(info)) if info and not cond else ""))


def _highest():
    cands = list(ENG_DIR.glob("Meta-DGTF-V*.py"))

    def ver(p):
        m = re.search(r"V(\d+)\.(\d+)\.(\d+)", p.name)
        return tuple(int(x) for x in m.groups()) if m else (0, 0, 0)

    cands.sort(key=ver)
    return cands[-1]


ENGINE = _highest()
_spec = importlib.util.spec_from_file_location("dgtf_v2413_served", ENGINE)
ENG = importlib.util.module_from_spec(_spec)
sys.modules["dgtf_v2413_served"] = ENG
_spec.loader.exec_module(ENG)
SRC = ENGINE.read_text(encoding="utf-8-sig")


def main():
    # A. 纯函数
    llm = SimpleNamespace(SERVED_SEEN={"qwen3.6-35b-a3b", "qwen3:4b-instruct"},
                          _local_endpoint=True)
    cfg_local = {"api": {"base_url": "http://127.0.0.1:8080/v1"}}
    blk = ENG._llm_served_block(llm, cfg_local)
    ck("A1 models 排序且含实际服务者",
       blk.get("models") == ["qwen3.6-35b-a3b", "qwen3:4b-instruct"], blk)
    ck("A2 endpoint 来自 config.api.base_url",
       blk.get("endpoint") == "http://127.0.0.1:8080/v1", blk)
    ck("A3 local=True（本地端点）", blk.get("local") is True, blk)

    llm2 = SimpleNamespace(SERVED_SEEN=set(), _local_endpoint=False)
    blk2 = ENG._llm_served_block(llm2, {"api": {
        "base_url": "https://api.deepseek.com/v1"}})
    ck("A4 云端端点 local=False 且 models 空表不炸",
       blk2.get("local") is False and blk2.get("models") == [], blk2)

    llm3 = SimpleNamespace()   # 无 SERVED_SEEN / _local_endpoint 属性也不炸
    blk3 = ENG._llm_served_block(llm3, {})
    ck("A5 缺属性的 llm/config 兜底不炸",
       blk3.get("models") == [] and blk3.get("local") is False
       and blk3.get("endpoint") == "", blk3)

    # B. 接线：_pack_result 必须调用（变异体：删掉接线行 ⇒ 红）
    m = re.search(r"def _pack_result\(.*?\n(.*?)(?=\n    def |\n\nclass |\Z)",
                  SRC, re.S)
    body = m.group(1) if m else ""
    ck("B1 _pack_result 接线 llm_served",
       '"llm_served": _llm_served_block(self.llm, self.config)' in body)
    ck("B2 _llm_served_block 定义存在",
       "def _llm_served_block(llm, config) -> dict:" in SRC)

    print("PASS %d / FAIL %d" % (len(P), len(F)))
    return 0 if not F else 1


if __name__ == "__main__":
    sys.exit(main())
