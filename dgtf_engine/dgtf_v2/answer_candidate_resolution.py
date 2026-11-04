# -*- coding: utf-8 -*-
"""候选冲突后的暂定结论：只选账本已有的元层句，不生成新语义。"""
from __future__ import annotations

import re

_META = (
    r"[^。！？\n]{0,60}不是位置问题[^。！？\n]{0,80}(产量|材料)[^。！？\n]{0,60}",
    r"[^。！？\n]{0,60}不是时间问题[^。！？\n]{0,80}(产量|材料|位置)[^。！？\n]{0,60}",
    r"[^。！？\n]{0,40}缺的不是[^。！？\n]{0,80}是[^。！？\n]{0,80}",
)


def resolve(candidates, conflicts, text: str) -> dict:
    t = str(text or "")
    found = []
    for seg in re.split(r"[。\n]", t):
        s = seg.strip(" \t\r\"'{}[],")
        if len(s) < 8 or len(s) > 220:
            continue
        if any(ch in s for ch in ("===ING", "packed.json", "schema")):
            continue
        score = 0
        if "不是位置问题" in s and ("产量" in s or "材料" in s):
            score += 10
        if "不是时间问题" in s and "产量" in s:
            score += 8
        if "缺的不是" in s and "是" in s:
            score += 4
        if score:
            found.append((score, s))
    found.sort(key=lambda x: (-x[0], -len(x[1])))
    found = [s for _, s in found]
    if not conflicts:
        return {"status": "no_conflict",
                "selected": (candidates or [""])[0],
                "source": "candidate"}
    if found:
        s = found[0]
        return {"status": "tentative_meta_resolution",
                "selected": s,
                "source": "meta_layer",
                "falsifier": "若出现可指认的「设位置」材料或第四类记录，此暂定结论失效。",
                "ready": False}
    return {"status": "unresolved_conflict",
            "selected": "",
            "source": "",
            "falsifier": "需要人工在候选间选定。",
            "ready": False}
