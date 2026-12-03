# -*- coding: utf-8 -*-
"""DSH token-meter 的 SA 回放计量：从会话历史与 trace 事件估算/汇总 token。"""
from __future__ import annotations

import json
from pathlib import Path

from dgtf_super_agent.src.context_budget import estimate_tokens
from dgtf_super_agent.src.session_projection import project_history


def meter_history(history) -> dict:
    proj = project_history(history)
    points = []
    for x in (history or [])[-24:]:
        if not isinstance(x, dict):
            continue
        text = str(x.get("task") or "") + "\n" + str(x.get("final") or "")
        points.append(estimate_tokens(text))
    return {"entries": proj.get("entries", 0),
            "chars": proj.get("chars", 0),
            "estimated_tokens": proj.get("estimated_tokens", 0),
            "points": points}


def meter_events(events) -> dict:
    rows = [e for e in (events or []) if isinstance(e, dict)]
    tokens = 0
    prompt = 0
    cache_hit = 0
    cache_miss = 0
    tool_calls = 0
    for e in rows:
        try:
            tokens += int(e.get("tokens") or e.get("total_tokens") or 0)
        except (TypeError, ValueError):
            pass
        try:
            prompt += int(e.get("prompt_tokens") or 0)
        except (TypeError, ValueError):
            pass
        try:
            cache_hit += int(e.get("cache_hit_tokens") or 0)
        except (TypeError, ValueError):
            pass
        try:
            cache_miss += int(e.get("cache_miss_tokens") or 0)
        except (TypeError, ValueError):
            pass
        if e.get("type") == "tool_call":
            tool_calls += 1
    return {"events": len(rows), "tokens": tokens, "prompt_tokens": prompt,
            "cache_hit_tokens": cache_hit, "cache_miss_tokens": cache_miss,
            "tool_calls": tool_calls}


def meter_trace(path) -> dict:
    p = Path(path or "")
    events = []
    try:
        if p.is_file():
            for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
                try:
                    obj = json.loads(line)
                except Exception:
                    continue
                if isinstance(obj, dict):
                    events.append(obj)
    except Exception:
        pass
    return meter_events(events)


def meter(history=None, trace_path="") -> dict:
    hist = meter_history(history or [])
    tr = meter_trace(trace_path)
    return {
        "ok": True,
        "history": hist,
        "trace": tr,
        "total_estimated_tokens": int(hist.get("estimated_tokens") or 0)
        + int(tr.get("tokens") or 0),
        "replay_available": bool(tr.get("events")),
    }
