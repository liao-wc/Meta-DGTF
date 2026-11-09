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

#: 候选 vs 正式答案的正面冲突（不是候选 vs 元层文本）。
#: A 的实例：候选说「创造只在被登记那一刻才成形」，答案说「判据只标记…不判创造本身」。
_CAND_TEXT_PAIRS = (
    (r"登记.{0,16}(成形|构成创造)",
     r"(判据|标记|记录).{0,16}(只|仅).{0,8}(标记|记录).{0,24}(不判|不构成|不是).{0,8}创造"),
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
    for pat_a, pat_b in _CAND_TEXT_PAIRS:
        if any(re.search(pat_a, c) for c in cs) and re.search(pat_b, t):
            out.append({"candidate": pat_a,
                        "meta_conflict": pat_b,
                        "kind": "candidate_vs_answer"})
    return out
