# -*- coding: utf-8 -*-
"""从过程账本里提取“对原问题的候选论断”，不生成新内容。"""
from __future__ import annotations

import json
import re
from typing import Iterable

_SPLIT = re.compile(r"[。！？!?；;\n]+")
_BAD = ("子问题", "锚点", "为什么", "是否", "如何", "？", "?",
        "===", "packed.json")
_STRONG = (r"不是.{0,40}而是", r"不是.{0,40}是", r"关系.{0,20}是",
           r"本层能说的是", r"反转在", r"留下的第一件东西")
_KEY = ("创造", "秩序")


def _walk(obj) -> Iterable[str]:
    if isinstance(obj, str):
        yield obj
    elif isinstance(obj, dict):
        for v in obj.values():
            yield from _walk(v)
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            yield from _walk(v)


def _norm(s: str) -> str:
    return re.sub(r"\s+", "", s)


def extract(question: str, views: dict, answer: str = "",
            limit: int = 5) -> list:
    texts = [str(answer or "")]
    texts.extend(_walk(views or {}))
    seen = set()
    scored = []
    for raw in texts:
        for piece in _SPLIT.split(raw):
            s = piece.strip(" -|*#\t\"'")
            if len(s) < 24 or len(s) > 360:
                continue
            if not all(k in s for k in _KEY):
                continue
            if any(b in s for b in _BAD):
                continue
            n = _norm(s)
            if n in seen:
                continue
            seen.add(n)
            score = 0
            if any(re.search(p, s) for p in _STRONG):
                score += 3
            if "创造与秩序的关系" in s:
                score += 2
            if "收据" in s or "签字" in s or "位置" in s:
                score += 1
            if "材料同源" in s or "分不开" in s or "说不清" in s:
                score += 1
            if score:
                scored.append((score, s))
    scored.sort(key=lambda x: (-x[0], -len(x[1])))
    out = []
    for _, s in scored:
        if any(_norm(s) == _norm(o) for o in out):
            continue
        out.append(s)
        if len(out) >= limit:
            break
    return out
