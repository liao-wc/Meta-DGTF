# -*- coding: utf-8 -*-
"""Adapt a real production engine packed artifact into unified V2 state."""
import json
from pathlib import Path

from .execution_state import (add_event, new_execution, set_agent_phase,
                              set_mainchain_layers, snapshot)


def load_packed(path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8", errors="replace"))


def build_from_packed(packed: dict, run_id: str = "") -> dict:
    packed = dict(packed or {})
    question = str(packed.get("question") or "")
    ex = new_execution(run_id or "production")
    route = packed.get("route") or []
    if isinstance(route, str):
        route = [route]
    views = packed.get("views") or {}
    layers = [str(x) for x in route] or [str(x) for x in (views.keys() if isinstance(views, dict) else [])]
    for layer in layers:
        set_agent_phase(ex, layer, "production",
                        {"source": "Meta-DGTF-V2.4.1", "entry": layer})
    closure = packed.get("all_closure") or packed.get("closure") or {}
    if not isinstance(closure, dict):
        closure = {"value": str(closure)}
    set_mainchain_layers(ex, layers, closure)
    add_event(ex, "production", "packed",
              {"version": "V2.4.1", "question": question[:500],
               "layers": layers, "rounds": packed.get("rounds")})
    return {"schema": "meta_dgtf.execution_state.v1",
            "run_id": ex["run_id"], "question": question,
            "answer": str(packed.get("self_text") or "")[:4000],
            "execution": snapshot(ex), "source": "production_packed"}


def find_latest_packed(outputs_dir) -> Path | None:
    root = Path(outputs_dir)
    files = sorted(root.glob("*.packed.json"), key=lambda p: p.stat().st_mtime,
                   reverse=True)
    return files[0] if files else None
