# -*- coding: utf-8 -*-
"""V2 unified execution state shared by Super-Agent and the main chain.

Schema is intentionally plain dict/JSON so App, Agent and engine can share it
without importing heavy runtime objects.
"""
import json
import time

SCHEMA = "meta_dgtf.execution_state.v1"


def new_execution(run_id: str = "") -> dict:
    return {"schema": SCHEMA, "run_id": str(run_id or ""),
            "created_at": time.time(),
            "agent": {"phases": [], "events": [], "review": {}},
            "mainchain": {"layers": [], "review": {}, "closure": {}},
            "trace": []}


def add_event(ex: dict, plane: str, typ: str, data: dict | None = None) -> dict:
    ev = {"ts": time.time(), "plane": str(plane or ""), "type": str(typ or ""),
          "data": dict(data or {})}
    ex.setdefault("trace", []).append(ev)
    return ev


def set_agent_phase(ex: dict, phase: str, status: str = "", data: dict | None = None) -> dict:
    row = {"phase": str(phase or ""), "status": str(status or ""),
           "data": dict(data or {}), "ts": time.time()}
    ex.setdefault("agent", {}).setdefault("phases", []).append(row)
    add_event(ex, "agent", "phase", row)
    return row


def set_mainchain_layers(ex: dict, layers, closure: dict | None = None) -> dict:
    ex.setdefault("mainchain", {})["layers"] = [str(x) for x in (layers or [])]
    if closure is not None:
        ex["mainchain"]["closure"] = dict(closure or {})
    add_event(ex, "mainchain", "layers", {"layers": ex["mainchain"]["layers"]})
    return ex["mainchain"]


def set_review(ex: dict, review: dict, plane: str = "both") -> dict:
    review = dict(review or {})
    if plane in ("agent", "both"):
        ex.setdefault("agent", {})["review"] = review
    if plane in ("mainchain", "both"):
        ex.setdefault("mainchain", {})["review"] = review
    add_event(ex, plane, "review", review)
    return review


def snapshot(ex: dict) -> dict:
    return json.loads(json.dumps(ex, ensure_ascii=False, default=str))
