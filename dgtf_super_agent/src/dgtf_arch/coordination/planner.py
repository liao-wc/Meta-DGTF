# -*- coding: utf-8 -*-
"""Plan a task into one or more capability nodes (DAG-ready)."""
from __future__ import annotations

from .. import contracts, symbolic
from .profile import build_profile
from .capabilities import select_engine

ORCH_SCHEMA = "meta_dgtf.super_agent.orchestration.v1"


def _route_for(engine: str) -> list:
    if engine in ("dgtf_engine", "kernel_engine", "dgtf_native"):
        return list(symbolic.ROUTE_PRESETS["research"])
    if engine == "agent_loop":
        return list(symbolic.ROUTE_PRESETS["tools"])
    if engine == "dry":
        return list(symbolic.ROUTE_PRESETS["dry"])
    return list(symbolic.ROUTE_PRESETS["chat"])


def _node(nid: str, engine: str, capability: str, instruction: str,
          *, depends_on=None, side_effect="none", budget=None) -> dict:
    return {"id": nid, "engine": engine, "capability": capability,
            "instruction": instruction, "depends_on": list(depends_on or []),
            "side_effect": side_effect, "budget": dict(budget or {}),
            "route": _route_for(engine)}


def build_plan(request: dict, registry=None, decision: dict = None,
               ctx: dict = None) -> dict:
    req = dict(request or {})
    c = dict(ctx or {})
    task = str(req.get("task") or "")
    profile = build_profile(task, c, req)
    selected = select_engine(profile, c)
    engine = str(selected.get("engine") or "backend_chain")
    if decision:
        picked = str(decision.get("engine") or "")
        if picked and not selected.get("explicit"):
            engine = picked
            selected = {"engine": picked, "score": selected.get("score", 0),
                        "why": ["oracle 兼容选择"], "explicit": False}
    nodes = [_node("n1", engine, profile["intent"], task,
                   side_effect=profile["side_effect"])]
    # 预留多节点：写/执行任务先研究再执行，依赖顺序明确。
    if (profile["side_effect"] in ("write", "execute")
            and profile.get("evidence_need")
            and str(c.get("orchestration") or "shadow") in ("auto", "shadow")):
        nodes = [
            _node("n1", "agent_loop", "read_tools",
                  "只读研究并收集证据，不要写入或执行；任务：" + task,
                  side_effect="read"),
            _node("n2", engine if engine in ("agent_loop", "backend_chain")
                   else "agent_loop", "execute", task,
                  depends_on=["n1"], side_effect=profile["side_effect"]),
        ]
    return {
        "schema": ORCH_SCHEMA,
        "profile": profile,
        "selected": selected,
        "nodes": nodes,
        "edges": [{"from": dep, "to": n["id"]}
                  for n in nodes for dep in n["depends_on"]],
        "max_parallel": max(1, min(3, int(c.get("orchestration_max_parallel") or 3))),
        "max_nodes": max(1, int(c.get("orchestration_max_nodes") or 6)),
        "shadow": str(c.get("orchestration") or "shadow") == "shadow",
    }
