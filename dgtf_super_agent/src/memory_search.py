# -*- coding: utf-8 -*-
"""Search SA long-term facts, journal and plan for relevant memories."""
from __future__ import annotations

import json
import re
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FACTS = ROOT / "dgtf_memory" / "self" / "learning_facts.json"
PLAN = ROOT / "dgtf_memory" / "self" / "douyin_plan.json"


def _load(p: Path) -> dict:
    try:
        return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else {}
    except Exception:
        return {}


def _tokens(q: str) -> list:
    q = (q or "").strip().lower()
    raw = re.findall(r"[a-z0-9_\-./]+|[\u4e00-\u9fff]{1,4}", q)
    out = []
    aliases = {
        "硬件": ["body", "hardware"], "显卡": ["gpu", "body"],
        "内存": ["memory", "body"], "抖音": ["douyin"],
        "作品": ["douyin", "work"], "发布": ["publish", "day2", "day3"],
        "记忆": ["facts", "memory"], "能力": ["capability"],
        "自反馈": ["feedback", "self"], "审计": ["audit", "capability"],
        "浏览器": ["browser", "mcp"], "发布页": ["publisher", "post"],
    }
    for t in raw:
        if len(t) >= 2 and t not in out:
            out.append(t)
            for a in aliases.get(t, []):
                if a not in out:
                    out.append(a)
    return out[:14]


def _flatten(obj, prefix=""):
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield from _flatten(v, prefix + "." + str(k) if prefix else str(k))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from _flatten(v, prefix + "[%s]" % i)
    else:
        yield prefix, obj


def search(query: str, limit: int = 8) -> dict:
    toks = _tokens(query)
    rows = []
    facts = _load(FACTS)
    for key, rec in (facts.get("facts") or {}).items():
        if not isinstance(rec, dict):
            rec = {"value": rec}
        domain = rec.get("domain") or str(key).split(".")[0]
        val = rec.get("value", rec)
        text = "%s %s %s" % (key, domain, json.dumps(val, ensure_ascii=False))
        low = text.lower()
        score = sum(low.count(t) for t in toks)
        if score:
            rows.append({"score": score, "source": "fact", "domain": domain,
                         "key": key, "text": str(val)[:600]})
    plan = _load(PLAN)
    for path, val in _flatten(plan):
        text = "%s %s" % (path, val)
        low = text.lower()
        score = sum(low.count(t) for t in toks)
        if score:
            rows.append({"score": score, "source": "plan", "domain": "douyin",
                         "key": path, "text": str(val)[:600]})
    for src in (ROOT / "dgtf_memory" / "self").glob("*journal*"):
        for path, val in _flatten(_load(src)):
            text = "%s %s" % (path, val)
            low = text.lower()
            score = sum(low.count(t) for t in toks)
            if score:
                rows.append({"score": score, "source": "journal", "domain": src.stem,
                             "key": path, "text": str(val)[:600]})
    rows.sort(key=lambda x: (-x["score"], x["source"]))
    return {"ok": True, "schema": "dgtf.memory_search.v1",
            "at": time.strftime("%Y-%m-%dT%H:%M:%S+08:00"),
            "query": query, "tokens": toks, "count": len(rows),
            "results": rows[:max(1, int(limit))]}


__all__ = ["search"]
