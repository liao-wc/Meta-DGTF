# -*- coding: utf-8 -*-
"""DSH session-projection / compaction-basic 的 SA 无模型适配层。

SA 的会话历史是紧凑的 {task, final, ts} 列表。这里提供：
- project_history: 确定性投影（条数、字符、run 数、token 估算）；
- compact_history: 保留最近 N 条完整，把更早的历史压成一段可读摘要；
不调用 LLM，不改原始 history，压缩结果带稳定标记，可回放/审计。
"""
from __future__ import annotations

import hashlib
import json

from dgtf_super_agent.src.context_budget import estimate_tokens


def _text(v) -> str:
    return str(v or "")


def _sha(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8", "replace")).hexdigest()[:12]


def project_history(history) -> dict:
    rows = [x for x in (history or []) if isinstance(x, dict)]
    tasks = [_text(x.get("task")) for x in rows]
    finals = [_text(x.get("final")) for x in rows]
    run_ids = sorted({_text(x.get("run_id")) for x in rows if x.get("run_id")})
    chars = sum(len(t) + len(f) for t, f in zip(tasks, finals))
    return {
        "entries": len(rows),
        "tasks": sum(1 for t in tasks if t),
        "with_final": sum(1 for f in finals if f),
        "chars": chars,
        "estimated_tokens": estimate_tokens("x" * chars),
        "run_ids": run_ids[-20:],
        "first_ts": rows[0].get("ts") if rows else None,
        "last_ts": rows[-1].get("ts") if rows else None,
        "last_task": tasks[-1][:300] if tasks else "",
        "last_final": finals[-1][:600] if finals else "",
    }


def compact_history(history, keep_recent: int = 8,
                    max_summary_chars: int = 2400) -> dict:
    """返回 {history, memory, projection, compacted}，原 history 不变。"""
    rows = [x for x in (history or []) if isinstance(x, dict)]
    keep = max(1, int(keep_recent or 8))
    recent = rows[-keep:]
    old = rows[:-keep]
    projection = project_history(rows)
    memory = ""
    if old:
        lines = []
        for x in old[-40:]:
            t = _text(x.get("task")).replace("\n", " ")[:80]
            f = _text(x.get("final")).replace("\n", " ")[:100]
            if t or f:
                lines.append("· " + (t or "(无任务)") + " → " + (f or "(无结论)"))
        body = "\n".join(lines)
        if len(body) > max_summary_chars:
            body = body[:max_summary_chars] + "…"
        memory = ("[更早会话摘要，共 %d 条，sha=%s]\n%s"
                  % (len(old), _sha(body), body))
    return {
        "history": recent,
        "memory": memory,
        "projection": projection,
        "compacted": bool(old),
        "dropped": max(0, len(old)),
        "kept": len(recent),
    }


def build_payload(history, memory: str = "", keep_recent: int = 8) -> dict:
    out = compact_history(history, keep_recent=keep_recent)
    mem = "\n\n".join(x for x in (_text(memory), out["memory"]) if x.strip())
    return {"history": out["history"], "memory": mem[-4000:],
            "projection": out["projection"],
            "compacted": out["compacted"],
            "dropped": out["dropped"]}


def summary(history) -> str:
    try:
        return json.dumps(project_history(history), ensure_ascii=False)
    except Exception:
        return "{}"
