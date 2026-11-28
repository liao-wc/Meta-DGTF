# -*- coding: utf-8 -*-
"""Default action runner: route an autonomous goal through the SA core."""
from __future__ import annotations

import time
from pathlib import Path


def _memory_hits(root, query: str, n: int = 3) -> list:
    try:
        from .memory import MemoryStore
        rows = MemoryStore(root).search(str(query or "")[:160], max(1, int(n)))
        out = []
        for row in rows:
            lesson = str(row.get("lesson") or "").strip()
            title = str(row.get("goal_title") or "").strip()
            if lesson:
                out.append((title + "：" + lesson)[:300])
        return out[:n]
    except Exception:  # noqa: BLE001
        return []


def run_sa_action(root=".", action: dict = None, ctx: dict = None) -> dict:
    from ..dgtf_arch import sa_core
    a = dict(action or {})
    c = dict(ctx or {})
    c.setdefault("root", str(Path(root).resolve()))
    c.setdefault("permission", "danger-full-access")
    c.setdefault("autonomy", "full")
    c.setdefault("allow_web", True)
    c.setdefault("fast_tool", bool(a.get("fast_tool")))
    c.setdefault("max_tool_steps", int(a.get("max_tool_steps") or 8))
    c.setdefault("max_tokens", 160000)
    c.setdefault("max_calls", 32)
    c.setdefault("task_timeout_s", int(a.get("timeout_s") or 1200))
    _task_text = str(a.get("task") or "")
    try:
        if a.get("dnt_state"):
            c["dnt_state"] = dict(a.get("dnt_state") or {})
        if a.get("evidence") is not None:
            c["evidence"] = list(a.get("evidence") or [])
        if a.get("hybrid_costs"):
            c["hybrid_costs"] = dict(a.get("hybrid_costs") or {})
        if a.get("prefer_cheap"):
            c["prefer_cheap"] = True
        if a.get("prefer_cloud"):
            c["prefer_cloud"] = True
        if isinstance(a.get("budget"), dict) and a.get("budget"):
            c["budget"] = dict(a.get("budget") or {})
    except Exception:  # noqa: BLE001
        pass
    _hits = _memory_hits(root, _task_text, 3)
    if _hits:
        c["memory_hits"] = _hits
        c.setdefault("hints", []).extend(_hits)
    plan = {"schema": "meta_dgtf.autonomy.action.v1",
            "request": {"task": str(a.get("task") or "")},
            "capability_class": str(a.get("capability_class") or "tools"),
            "budget": {"max_tokens": 160000, "max_calls": 32,
                       "max_wall_s": int(a.get("timeout_s") or 1200)},
            "decision": {"capability_class": str(a.get("capability_class") or "tools")},
            "dispatch_plan": {}, "route": [], "engine": "sa_core",
            "orchestration": {}}
    t0 = time.time()
    out = sa_core.run_core(plan, c, emit=a.get("emit"))
    try:
        _m = out.setdefault("meta", {})
        if _hits:
            _m["memory_hits"] = len(_hits)
            _m["memory_hit_titles"] = [str(x).split("：", 1)[0][:80]
                                       for x in _hits[:3]]
    except Exception:  # noqa: BLE001
        pass
    return {"ok": bool(out.get("ok")), "answer": str(out.get("answer") or ""),
            "engine": "sa_core", "meta": out.get("meta") or {},
            "result": out, "elapsed_s": round(time.time() - t0, 1),
            "error": "" if out.get("ok") else str(out.get("stop_reason") or "")}
