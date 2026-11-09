# -*- coding: utf-8 -*-
"""V2 playbook：召回 / 晋升 / 淘汰（文件级，可审计）。"""
from __future__ import annotations

import json
import re
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PB = ROOT / "dgtf_memory" / "v2_playbook.json"


def _load() -> dict:
    try:
        d = json.loads(PB.read_text(encoding="utf-8"))
        if isinstance(d, dict):
            d.setdefault("entries", {})
            return d
    except Exception:  # noqa: BLE001
        pass
    return {"schema": "dgtf.v2_playbook.v1", "entries": {}, "updated_at": ""}


def _save(d: dict) -> None:
    d["updated_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    PB.parent.mkdir(parents=True, exist_ok=True)
    tmp = PB.with_suffix(".tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(PB)


def _tokens(s: str) -> set:
    return set(re.findall(r"[A-Za-z0-9_]{2,}|[\u4e00-\u9fff]{1,2}", str(s or "").lower())) - {
        "什么", "怎么", "如何", "为什么", "一个", "我们", "可以", "这个", "那个"}


def recall(question: str, top_k: int = 3) -> list:
    d = _load()
    q = _tokens(question)
    rows = []
    for k, e in (d.get("entries") or {}).items():
        if not isinstance(e, dict) or e.get("status") != "active":
            continue
        ov = len(q & _tokens(str(e.get("question") or "") + " " + str(k)))
        if ov <= 0:
            continue
        rows.append((ov, float(e.get("weight") or 0), e))
    rows.sort(key=lambda x: (-x[0], -x[1]))
    return [dict(e) for _, _, e in rows[:max(1, int(top_k))]]


def learn(question: str, doc: dict) -> dict:
    q = str(question or "").strip()
    if not q:
        return {}
    d = _load()
    entries = d.setdefault("entries", {})
    key = q[:80]
    e = entries.get(key) or {"key": key, "question": q, "support": 0,
                             "defeaters": 0, "weight": 0.4,
                             "status": "shadow", "created_at": time.strftime("%Y-%m-%dT%H:%M:%S")}
    asum = (doc.get("quality") or {}).get("answer_summary") or {}
    ans = str(asum.get("answer") or "")
    ext = doc.get("external_validation") or {}
    ok = (len(ans.strip()) >= 80 and str(ext.get("status") or "") in ("pass", "partial"))
    if ok:
        e["support"] = int(e.get("support") or 0) + 1
        e["weight"] = min(1.0, float(e.get("weight") or 0.4) + 0.2)
        e["status"] = "active" if (e["support"] >= 3 and e["weight"] >= 0.6) else "shadow"
    else:
        e["defeaters"] = int(e.get("defeaters") or 0) + 1
        e["weight"] = max(0.0, float(e.get("weight") or 0.4) - 0.25)
        if e["defeaters"] >= 3 or e["weight"] <= 0.1:
            e["status"] = "dropped"
        elif e["status"] == "active":
            e["status"] = "shadow"
    e["last_seen"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    e["last_quality"] = str(asum.get("answer_quality") or "")
    e["last_external"] = str(ext.get("status") or "")
    entries[key] = e
    _save(d)
    return {"key": key, "status": e["status"], "support": e["support"],
            "defeaters": e["defeaters"], "weight": e["weight"],
            "active_n": sum(1 for x in entries.values()
                            if isinstance(x, dict) and x.get("status") == "active"),
            "dropped_n": sum(1 for x in entries.values()
                             if isinstance(x, dict) and x.get("status") == "dropped")}


def inject(question: str) -> str:
    rows = recall(question, 3)
    if not rows:
        return ""
    return "【V2 playbook 历史经验】\n" + "\n".join(
        "- [%s w=%.2f] %s" % (r.get("status"), float(r.get("weight") or 0),
                              str(r.get("question") or "")[:120]) for r in rows)
