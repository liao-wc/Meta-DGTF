# -*- coding: utf-8 -*-
"""Default action runner: route an autonomous goal through the SA core."""
from __future__ import annotations

import time
from pathlib import Path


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
    return {"ok": bool(out.get("ok")), "answer": str(out.get("answer") or ""),
            "engine": "sa_core", "meta": out.get("meta") or {},
            "result": out, "elapsed_s": round(time.time() - t0, 1),
            "error": "" if out.get("ok") else str(out.get("stop_reason") or "")}
