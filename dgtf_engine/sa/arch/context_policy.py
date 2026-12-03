# -*- coding: utf-8 -*-
"""上下文预算 / 稳定前缀策略（V4.1 风格缓存与长上下文的最小实现）。

排序稳定、渲染可重复；相同输入始终得到相同前缀，便于 KV/prefix 缓存复用。
"""
from __future__ import annotations


def compact_text(text: str, max_chars: int = 1600) -> str:
    t = " ".join(str(text or "").split())
    n = max(1, int(max_chars or 1600))
    return t if len(t) <= n else (t[:max(0, n - 1)] + "…")


def stable_prefix(sections: list) -> str:
    """sections: [(title, body)]；稳定排序 + 固定标题格式。"""
    out = []
    for title, body in (sections or []):
        t = compact_text(title, 80)
        b = compact_text(body, 4000)
        if b:
            out.append("【%s】%s" % (t, b))
    return "\n".join(out)


def select_by_budget(items: list, render, max_chars: int = 1600) -> list:
    """按给定顺序选到预算上限；不重排，保证前缀稳定。"""
    out, used = [], 0
    limit = max(1, int(max_chars or 1600))
    for it in (items or []):
        s = str(render(it) if callable(render) else it or "")
        if not s:
            continue
        if used + len(s) > limit and out:
            break
        out.append(it)
        used += len(s)
    return out


def memory_budget(sections: list, max_chars: int = 1600) -> str:
    return compact_text(stable_prefix(sections), max_chars)
