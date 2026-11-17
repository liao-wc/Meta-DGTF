# -*- coding: utf-8 -*-
"""关系综合候选：从候选中挑一条关系命题，标 tentative，不改 ready。"""
from __future__ import annotations

import re
from typing import Iterable

_TOPIC_SPLIT = re.compile(r"如何理解|关系|本质|是什么|为什么|[？?]")
_REL = re.compile(r"不是|并非|是|在于|取决于|互为|互相|构成|生成|并存|先于|后于")


def _topics(question: str) -> list:
    q = str(question or "")
    m = re.search(
        r"(?:如何理解|怎样理解|怎么理解)?"
        r"([\u4e00-\u9fa5]{2,8}?)(?:与|和|跟|同)"
        r"([\u4e00-\u9fa5]{2,8}?)(?:的)?(?:关系|本质|区别)", q)
    if m:
        return [m.group(1), m.group(2)]
    m2 = re.search(r"([\u4e00-\u9fa5]{2,8})(?:与|和|跟|同)([\u4e00-\u9fa5]{2,8})", q)
    if m2:
        return [m2.group(1), m2.group(2)]
    return []


def synthesize(question: str, candidates: Iterable[str]) -> dict:
    q = str(question or "")
    topics = _topics(q)
    cs = [str(c) for c in (candidates or []) if str(c).strip()]
    if not topics:
        return {"schema": "dgtf.relation_synthesis.v1", "status": "n/a",
                "reason": "题面未能抽出两个关系项"}
    scored = []
    for c in cs:
        if not all(t in c for t in topics):
            continue
        if not _REL.search(c):
            continue
        # 去重、偏好短句、偏好带“不是…是…”的对比句
        score = 2.0 if ("不是" in c and "是" in c) else 1.0
        score += min(len(c), 160) / 1000.0
        scored.append((score, c))
    if not scored:
        return {"schema": "dgtf.relation_synthesis.v1", "status": "empty",
                "topics": topics, "reason": "候选中没有同时含两个关系项的句子"}
    scored.sort(key=lambda x: (-x[0], len(x[1])))
    top = scored[0][1]
    alts = [c for _, c in scored[1:4]]
    return {
        "schema": "dgtf.relation_synthesis.v1",
        "status": "tentative",
        "topics": topics,
        "answer": top,
        "alternatives": alts,
        "falsifier": "若出现一条独立材料同时含两个关系项并推翻该句，则该句失效",
        "reason": "候选综合，未经人工确认；不改变 answer_ready",
    }
