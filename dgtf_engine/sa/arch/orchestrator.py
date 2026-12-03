# -*- coding: utf-8 -*-
"""L3 编排层：把 oracle 的 Decision 变成可执行的 ExecPlan。

只做计划（纯函数 + 一次 oracle 决策），不执行、不写产物目录。
"""
from __future__ import annotations

from pathlib import Path

from dgtf_engine.sa.arch import contracts, oracle, symbolic
from dgtf_engine.sa.arch.coordination import build_plan


def plan(request: dict, registry, feedback=None) -> dict:
    req = dict(request or {})
    decision = oracle.decide(req, registry, feedback=feedback)
    route = symbolic.normalize_route(decision.get("route"),
                                     symbolic.ROUTE_PRESETS["chat"])
    root = Path(req.get("root") or contracts.default_root())
    run_id = contracts.sanitize_run_id(req.get("run_id") or contracts.new_run_id())
    artifact_dir = root / "dgtf_memory" / "super_agent_runs" / run_id
    try:
        orchestration = build_plan(req, registry, decision=decision,
                                   ctx=req.get("ctx") or {})
    except Exception as exc:  # noqa: BLE001
        orchestration = {"schema": "meta_dgtf.super_agent.orchestration.v1",
                         "error": "%s: %s" % (type(exc).__name__,
                                              str(exc)[:200]),
                         "nodes": []}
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
        "orchestration": orchestration,
        "task_profile": dict(orchestration.get("profile") or {}),
        "capability_class": str((decision or {}).get("capability_class") or "answer"),
        "artifact_dir": str(artifact_dir),
    }
