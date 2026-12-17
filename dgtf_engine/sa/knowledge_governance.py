# -*- coding: utf-8 -*-
"""技术知识治理：时效/权威/去重排序（供 SA 检索层消费）。

2026 前沿共识：上下文工程的上限取决于知识是否**可检索、可版本化、可授权**。
知识库不是 append-only 越堆越多；检索前要按「时效 + 权威 + 去重」重新排序，
只把当前可信版本喂进 agent 上下文，不删原文（历史仍可追溯）。

本模块纯函数、无网络、不改知识库文件；只影响检索排序与附带的 provenance 元数据。
"""
from __future__ import annotations

import hashlib
import json
import re
import time
from pathlib import Path

DEFAULT_MAX_AGE_DAYS = 90
SNAPSHOT_REL = "docs/reports/knowledge_governance_latest.json"

# 官方/一手来源优先；社区/未知来源最后。
AUTHORITY_DOMAINS = (
    "api-docs.deepseek.com", "docs.deepseek.com", "platform.deepseek.com",
    "platform.openai.com", "docs.openai.com", "docs.anthropic.com",
    "ai.google.dev", "developers.google.com", "learn.microsoft.com",
    "docs.python.org", "developer.mozilla.org", "arxiv.org",
)

_TRACKING_Q = frozenset({
    "ref", "source", "utm_source", "utm_medium", "utm_campaign",
    "utm_term", "utm_content", "spm",
})


def _sha(s) -> str:
    return hashlib.sha256(str(s or "").encode("utf-8", "replace")).hexdigest()[:16]


def _canon_url(u: str) -> str:
    try:
        from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
        p = urlsplit(str(u or ""))
        if not p.scheme or not p.netloc:
            return ""
        q = [(k, v) for k, v in parse_qsl(p.query, keep_blank_values=True)
             if k.lower() not in _TRACKING_Q]
        return urlunsplit((p.scheme.lower(), p.netloc.lower(),
                           (p.path or "/").rstrip("/") or "/",
                           urlencode(q), ""))
    except Exception:  # noqa: BLE001
        return ""


def _keys(row: dict) -> set:
    ks = set()
    cu = _canon_url(row.get("url"))
    if cu:
        ks.add("u:" + cu)
    title = re.sub(r"\s+", " ", str(row.get("title") or "")).strip().lower()
    if title:
        ks.add("t:" + title[:160])
    body = (str(row.get("content") or "") + " " +
            str(row.get("claim") or row.get("summary") or "")).strip()
    if body:
        ks.add("f:" + hashlib.sha1(body[:1200].encode("utf-8", "replace")).hexdigest())
    return ks


def _ts(row: dict) -> float:
    for k in ("retrieved_at", "fetched_at", "ts", "published_ts"):
        try:
            v = float(row.get(k) or 0)
            if v > 1_000_000_000:
                return v
        except Exception:  # noqa: BLE001
            continue
    return 0.0


def normalize(row: dict, max_age_days: int = DEFAULT_MAX_AGE_DAYS) -> dict:
    d = dict(row or {})
    ts = _ts(d)
    age = round((time.time() - ts) / 86400.0, 2) if ts else None
    domain = ""
    u = str(d.get("url") or "")
    if "://" in u:
        domain = u.split("/")[2].lower()
    authority = 2 if any(domain == h or domain.endswith("." + h)
                         for h in AUTHORITY_DOMAINS) else 1
    stale = bool(age is not None and age > max(1, int(max_age_days)))
    d["_governance"] = {
        "entry_id": _sha(u or d.get("title") or d.get("claim") or json.dumps(d, default=str)[:200]),
        "retrieved_at": ts,
        "age_days": age,
        "stale": stale,
        "authority": authority,
        "domain": domain,
        "status": ("stale_authoritative" if stale and authority == 2
                   else ("stale" if stale else ("fresh" if age is not None else "unknown_age"))),
    }
    return d


def govern(rows, max_age_days: int = DEFAULT_MAX_AGE_DAYS, limit: int = 300) -> list:
    """去重 + 时效/权威排序；不删原文，只决定检索优先级。"""
    out, seen = [], set()
    src = list(rows or [])
    # 先按时间倒序，保证每组重复保留最新一条。
    src.sort(key=lambda x: _ts(x), reverse=True)
    for raw in src:
        if not isinstance(raw, dict):
            continue
        ks = _keys(raw)
        if ks and (ks & seen):
            continue
        if ks:
            seen.update(ks)
        out.append(normalize(raw, max_age_days))
    # 新 → 权威 → 时效；stale/无时间戳排最后，不会被主动删除。
    out.sort(key=lambda d: (
        0 if not d["_governance"]["stale"] else 1,
        0 if d["_governance"]["age_days"] is not None else 1,
        -int(d["_governance"]["authority"]),
        -float(d["_governance"]["retrieved_at"] or 0),
    ))
    return out[:max(1, int(limit or 300))]


def snapshot(root=".", max_age_days: int = DEFAULT_MAX_AGE_DAYS) -> dict:
    """生成知识治理快照证据（可复用 read_knowledge 的读取口径）。"""
    try:
        root = Path(root or ".").resolve()
        p = root / "dgtf_memory" / "agent_knowledge.jsonl"
        rows = []
        if p.is_file():
            for ln in p.read_text(encoding="utf-8", errors="replace").splitlines():
                try:
                    d = json.loads(ln)
                    if isinstance(d, dict):
                        rows.append(d)
                except Exception:  # noqa: BLE001
                    continue
        g = govern(rows, max_age_days=max_age_days, limit=10000)
        statuses = {}
        domains = {}
        for x in g:
            st = str(x["_governance"]["status"])
            statuses[st] = statuses.get(st, 0) + 1
            dom = str(x["_governance"]["domain"])
            if dom:
                domains[dom] = domains.get(dom, 0) + 1
        out = {
            "schema": "dgtf.sa.knowledge_governance.v1",
            "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "source": str(p),
            "total": len(rows),
            "governed": len(g),
            "duplicates_removed": len(rows) - len(g),
            "max_age_days": max_age_days,
            "status_counts": statuses,
            "top_domains": dict(sorted(domains.items(),
                                        key=lambda kv: -kv[1])[:10]),
        }
        dst = root / SNAPSHOT_REL
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                       encoding="utf-8")
        return {"ok": True, **out}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": "%s: %s" %
                (type(exc).__name__, str(exc)[:200])}
