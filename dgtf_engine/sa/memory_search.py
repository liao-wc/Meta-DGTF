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

# Chinese concept -> fact-key / value fragments.
_ALIASES = {
    "项目": ["project"], "工程": ["project"],
    "python": ["python", "code"], "py": ["python", "code"],
    "文件": ["file", "files", "py"], "代码": ["code", "python"],
    "接口": ["api"], "api": ["api"],
    "测试": ["test", "tests"], "用例": ["test", "tests"],
    "系统": ["os", "hardware", "system"],
    "操作系统": ["os", "hardware"],
    "硬件": ["hardware", "body"],
    "逻辑": ["logical", "cpu"], "cpu": ["cpu", "logical"],
    "内存": ["memory", "total_gb", "ram"], "ram": ["memory"],
    "显卡": ["gpu", "nvidia"], "gpu": ["gpu"],
    "磁盘": ["disk", "disks"], "硬盘": ["disk", "disks"],
    "版本": ["version", "python", "git", "dev"],
    "字符": ["chars", "readme"], "readme": ["readme", "chars"],
    "发布": ["release", "app_releases", "publish"],
    "报告": ["report", "reports", "evidence"],
    "证据": ["evidence", "report"],
    "文档": ["docs", "doc"],
    "技能": ["skill", "skills"], "教训": ["lesson", "lessons"],
    "记忆": ["memory", "facts"], "事实": ["fact", "facts"],
    "能力": ["capability"], "自反馈": ["feedback", "self"],
    "审计": ["audit", "capability"], "浏览器": ["browser", "mcp"],
    "抖音": ["douyin"], "作品": ["douyin", "work"],
    "发布页": ["publisher", "post"], "模型": ["model", "llm"],
    "引擎": ["engine", "dgtf"], "任务": ["task", "mission"],
}
_STOP = {"多少", "几个", "什么", "哪些", "是什么", "一共", "当前", "现在", "本机",
         "项目", "有多少", "多少个", "多少份", "是多少", "请问", "一下", "的"}


def _load(p: Path) -> dict:
    try:
        return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else {}
    except Exception:
        return {}


def _tokens(q: str) -> list:
    q = (q or "").strip().lower()
    out = []

    def _push(t):
        t = str(t or "").strip().lower()
        if len(t) < 2 or t in _STOP or t in out:
            return
        out.append(t)
        for a in _ALIASES.get(t, []):
            if a not in out:
                out.append(a)

    # English / numbers / dotted identifiers
    for t in re.findall(r"[a-z][a-z0-9_\-./]{1,}", q):
        _push(t)
    # CJK: known concepts first (substring match), then 2-char grams
    for k in _ALIASES:
        if k in q:
            _push(k)
    for run in re.findall(r"[\u4e00-\u9fff]{2,}", q):
        for i in range(len(run) - 1):
            g = run[i:i + 2]
            if g not in _STOP:
                _push(g)
    return out[:24]


def _flatten(obj, prefix=""):
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield from _flatten(v, prefix + "." + str(k) if prefix else str(k))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from _flatten(v, prefix + "[%s]" % i)
    else:
        yield prefix, obj


_INTENTS = [
    (("发布", "版本"), ["app_releases"]),
    (("发布",), ["app_releases", "release"]),
    (("测试", "文件"), ["code.tests", "tests"]),
    (("测试",), ["tests", "test"]),
    (("证据", "报告"), ["project.evidence", "evidence"]),
    (("报告",), ["evidence", "reports"]),
    (("证据",), ["project.evidence", "evidence"]),
    (("python", "版本"), ["dev.python", "python"]),
    (("git", "版本"), ["dev.git", "git"]),
    (("内存",), ["hardware.memory", "memory"]),
    (("操作系统",), ["hardware.os", "os"]),
    (("显卡",), ["gpu", "nvidia"]),
    (("字符",), ["readme_chars", "chars"]),
    (("文件",), ["file_count", "python_files", "files"]),
    (("接口",), ["api_map", "api"]),
    (("逻辑",), ["logical", "cpu"]),
]


_AUTHORITY = {"hardware": 4, "dev": 4, "code": 4, "project": 3,
              "self": 2, "ops": 2, "memory": 2, "tools": 2,
              "body": 0, "apps_catalog": -3, "docs_inventory": -3}


def _authority(key: str) -> int:
    return _AUTHORITY.get(str(key).split(".")[0], 1)


def _scalar_bonus(query: str, val) -> int:
    q = str(query or "")
    numeric_q = any(w in q for w in ("多少", "几个", "几份", "数量", "几个", "多少次"))
    if numeric_q and isinstance(val, (int, float)) and not isinstance(val, bool):
        return 2
    return 0


def _intent_boost(query: str, text: str, key: str) -> int:
    q = str(query or "").lower()
    key_low = str(key).lower()
    low = (key_low + " " + str(text)).lower()
    boost = 0
    for terms, needles in _INTENTS:
        if not all(t in q for t in terms):
            continue
        for n in needles:
            n = n.lower()
            if n in key_low:
                boost += 20
            elif n in low:
                boost += 12
    return boost


def _score(text: str, key: str, toks: list) -> int:
    low = text.lower()
    key_low = str(key).lower()
    parts = set(re.split(r"[._\[\]]+", key_low))
    score = 0
    for t in toks:
        n = low.count(t)
        if n:
            score += min(n, 3)
        if t in parts:
            score += 3
        elif len(t) >= 3 and (t in key_low):
            score += 2
    return score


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
        score = (_score(text, key, toks) + _intent_boost(query, text, key)
                 + _authority(key) + _scalar_bonus(query, val))
        if score:
            rows.append({"score": score, "source": "fact", "domain": domain,
                         "key": key, "text": json.dumps(val, ensure_ascii=False)[:800]})
    plan = _load(PLAN)
    for path, val in _flatten(plan):
        text = "%s %s" % (path, val)
        score = _score(text, path, toks)
        if score:
            rows.append({"score": score, "source": "plan", "domain": "douyin",
                         "key": path, "text": str(val)[:600]})
    for src in (ROOT / "dgtf_memory" / "self").glob("*journal*"):
        for path, val in _flatten(_load(src)):
            text = "%s %s" % (path, val)
            score = _score(text, path, toks)
            if score:
                rows.append({"score": score, "source": "journal", "domain": src.stem,
                             "key": path, "text": str(val)[:600]})
    rows.sort(key=lambda x: (-x["score"], x["source"], len(str(x.get("key") or ""))))
    return {"ok": True, "schema": "dgtf.memory_search.v2",
            "at": time.strftime("%Y-%m-%dT%H:%M:%S+08:00"),
            "query": query, "tokens": toks, "count": len(rows),
            "results": rows[:max(1, int(limit))]}


def ask(query: str, limit: int = 8) -> dict:
    """Return the best matching fact as an answer plus evidence."""
    r = search(query, limit=limit)
    rows = r.get("results") or []
    best = next((x for x in rows if x.get("source") == "fact"), {})
    if not best or int(best.get("score") or 0) < 20:
        return {"ok": True, "answered": False, "query": query,
                "answer": "", "key": "", "reason": "low_confidence",
                "results": rows[:3]}
    return {"ok": True, "answered": True, "query": query,
            "answer": str(best.get("text") or ""), "key": best.get("key"),
            "domain": best.get("domain"), "score": best.get("score"),
            "results": rows[:3]}


__all__ = ["search", "ask"]
