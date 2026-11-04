# -*- coding: utf-8 -*-
"""候选答案冲突检测：只做模式识别，不自动选定答案。"""
from __future__ import annotations

import re
from typing import Iterable

_PAIRS = (
    (r"位置", r"不是位置问题.{0,40}(产量|材料)"),
    (r"签字", r"不是位置问题"),
    (r"先后", r"不是谁先谁后"),
    (r"计数|复用次数", r"不是数复用次数"),
)


def detect_conflicts(candidates: Iterable[str], text: str) -> list:
    """返回候选与账本元层结论之间的模式冲突；启发式，不是语义判断。"""
    cs = [str(c) for c in candidates or []]
    t = str(text or "")
    out = []
    for pat_a, pat_b in _PAIRS:
        a = [c for c in cs if re.search(pat_a, c)]
        if not a:
            continue
        if re.search(pat_b, t):
            out.append({"candidate": pat_a,
                        "meta_conflict": pat_b,
                        "kind": "candidate_vs_meta"})
    return out
