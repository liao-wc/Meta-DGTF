# -*- coding: utf-8 -*-
"""L3 编排层：把 oracle 的 Decision 变成可执行的 ExecPlan。

只做计划（纯函数 + 一次 oracle 决策），不执行、不写产物目录。
"""
from __future__ import annotations

from pathlib import Path

from . import contracts, oracle, symbolic


def plan(request: dict, registry, feedback=None) -> dict:
    req = dict(request or {})
    decision = oracle.decide(req, registry, feedback=feedback)
    route = symbolic.normalize_route(decision.get("route"),
                                     symbolic.ROUTE_PRESETS["chat"])
    root = Path(req.get("root") or contracts.default_root())
    run_id = contracts.sanitize_run_id(req.get("run_id") or contracts.new_run_id())
    artifact_dir = root / "dgtf_memory" / "super_agent_runs" / run_id
    return {
        "schema": contracts.DECISION_SCHEMA,
        "request": req,
        "run_id": run_id,
        "decision": decision,
        "dispatch_plan": dict(decision.get("plan") or {}),
        "route": list(route),
        "engine": str(decision.get("engine") or "backend_chain"),
        "budget": dict(decision.get("budget") or {}),
        "stop_conditions": {
            "max_lanes": len(route),
            "max_wall_s": float((decision.get("budget") or {}).get("max_wall_s") or 240),
            "max_steps": int((decision.get("budget") or {}).get("max_steps") or 4),
            "fail_closed": True,
        },
        "artifact_dir": str(artifact_dir),
    }
