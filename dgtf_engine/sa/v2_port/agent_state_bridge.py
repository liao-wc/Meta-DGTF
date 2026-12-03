# -*- coding: utf-8 -*-
"""Parse a Super-Agent session trace into the unified V2 execution state."""
import json
from pathlib import Path

from .execution_state import add_event, new_execution, set_agent_phase, set_review


def load_agent_trace(path) -> dict:
    events = []
    p = Path(path)
    if p.is_file():
        for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                events.append(json.loads(line))
            except Exception:
                continue
    return events


def build_execution(trace_path, run_id: str = "", layer_snapshot: dict | None = None) -> dict:
    events = load_agent_trace(trace_path)
    ex = new_execution(run_id or Path(str(trace_path)).stem)
    for ev in events:
        typ = str(ev.get("type") or "")
        if typ == "phase":
            set_agent_phase(ex, str(ev.get("phase") or ev.get("name") or ""),
                            str(ev.get("status") or ""), ev)
        elif typ in ("tool_call", "tool_result", "review", "repair", "text"):
            add_event(ex, "agent", typ, {"text": str(ev.get("text") or "")[:1000],
                                         "tool": str(ev.get("tool") or ""),
                                         "negative": ev.get("negative"),
                                         "attempt": ev.get("attempt"),
                                         "chars": ev.get("chars"),
                                         "delta": ev.get("delta")})
        elif typ == "done":
            add_event(ex, "agent", "done", {"status": ev.get("status"),
                                            "review_repairs": ev.get("review_repairs"),
                                            "repair_deltas": ev.get("repair_deltas")})
            if ev.get("review_repairs") or ev.get("review"):
                set_review(ex, {"review_repairs": ev.get("review_repairs"),
                                "repair_deltas": ev.get("repair_deltas"),
                                "review": ev.get("review")}, plane="agent")
    if layer_snapshot:
        layers = layer_snapshot.get("executed_layers") or []
        ex.setdefault("mainchain", {})["layers"] = [str(x) for x in layers]
        ex["mainchain"]["closure"] = dict(layer_snapshot.get("review") or {})
        if layer_snapshot.get("review"):
            set_review(ex, layer_snapshot["review"], plane="mainchain")
        add_event(ex, "mainchain", "layer_snapshot", {"layers": layers})
    return ex
