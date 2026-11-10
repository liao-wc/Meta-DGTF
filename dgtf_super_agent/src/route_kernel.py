"""Unified route kernel: fixed v2main chain and Team state-machine route.

Both modes share the same lane executor and produce one snapshot shape.
"""
from __future__ import annotations

import json
import uuid
from pathlib import Path

from .v2_chain_tools import make_workspace_executor, structural_review
from .contracts import StepResult


def _emit_tools(emit, lane, details):
    for td in (details or []):
        tool = str(td.get("tool") or "")
        emit({"type": "tool_call", "phase": str(lane), "tool": tool,
              "args": td.get("args") or {}})
        emit({"type": "tool_result", "phase": str(lane), "tool": tool,
              "ok": bool(td.get("ok", True)),
              "output": str(td.get("summary") or "")[:1200]})


def _run_fixed(task, root, out_dir, emit):
    from .v2_chain_runner import run_workspace_chain

    def chain_emit(ev):
        typ = str(ev.get("type") or "")
        phase = str(ev.get("phase") or "")
        data = ev.get("data") or {}
        if typ == "layer_done":
            _emit_tools(emit, phase, data.get("tool_details") or [])
            emit({"type": "phase", "phase": phase, "status": "done",
                  "summary": "固定主链 %s 完成，%d 字" % (
                      phase, data.get("chars") or 0)})
        elif typ == "review":
            emit({"type": "review", "text": str(data.get("text") or "")[:1000],
                  "negative": data.get("negative")})

    snap, path = run_workspace_chain(task, root, out_dir, emit=chain_emit)
    return {
        "schema": "meta_dgtf.super_agent.route_kernel.v1",
        "run_id": snap.get("run_id") or ("route-" + uuid.uuid4().hex[:10]),
        "task": task, "mode": "fixed", "route": ["0", "1", "both", "all"],
        "status": snap.get("status") or "done",
        "answer": str(snap.get("answer") or ""),
        "lanes": snap.get("lanes") or [],
        "review": snap.get("review") or {},
        "state_machine": {},
        "cached": bool(snap.get("cached")),
        "saved": str(path),
    }


def _run_state(task, root, out_dir, emit, permission="read-only",
               max_steps=8, max_tokens=0, max_wall=0.0,
               route=None, policy="dialectic", checkpoint_file=""):
    from .team import StatefulChainTeam

    route = list(route or ("0", "1", "both", "all"))
    workspace = make_workspace_executor(root, permission=permission)

    class _LaneExecutor:
        def __init__(self, lane):
            self.lane = lane

        def execute(self, step, state):
            lane = self.lane
            raw = workspace(lane, {"task": getattr(state.goal, "question", "")})
            _emit_tools(emit, lane, raw.get("tool_details") or [])
            ok = str(raw.get("status") or "done") == "done"
            data = {"tool_details": raw.get("tool_details") or [],
                    "candidates": 1 if lane == "0" else 0,
                    "answers": 1 if lane == "1" else 0,
                    "threads": 1 if lane == "both" else 0,
                    "actions": 1 if lane == "all" else 0}
            if lane == "0":
                data["tension"] = True
            if lane == "1":
                data["decision"] = True
            return StepResult(step_id=lane, ok=ok,
                              summary=str(raw.get("output") or ""), data=data)

    def on_step(kind, step, state, **kw):
        phase = str(step.step_id)
        if str(kind) == "start":
            emit({"type": "phase", "phase": phase, "status": "start",
                  "title": str(getattr(step, "title", "") or "")})
        else:
            res = kw.get("result")
            emit({"type": "phase", "phase": phase, "status": "done",
                  "summary": str(getattr(res, "summary", "") or "")[:500]})

    team = StatefulChainTeam(
        {lane: _LaneExecutor(lane) for lane in route},
        route=route, target_route=route, rounds=1,
        max_steps=max(4, int(max_steps or 8)),
        max_tokens=max(0, int(max_tokens or 0)),
        max_wall_seconds=max(0.0, float(max_wall or 0)),
        checkpoint_path=(Path(checkpoint_file) if checkpoint_file else None),
        policy=str(policy or "dialectic"), on_step=on_step)
    out = team.run(task)
    total = out.get("total") or {}
    syn = out.get("synthesis") or {}
    parts = []
    for s in (total.get("steps") or []):
        txt = str(s.get("summary") or "").strip()
        if txt and txt not in parts:
            parts.append(txt)
    answer = "\n\n".join(parts).strip() or str(
        syn.get("answer") or total.get("answer") or "").strip()
    review_text = structural_review(answer)
    negative = review_text.startswith("复核未通过")
    status = "blocked" if negative else str(total.get("status") or "done")
    run_id = str(total.get("run_id") or ("route-" + uuid.uuid4().hex[:10]))
    lanes = [{"lane": str(s.get("step_id") or ""),
              "status": "done" if s.get("ok") else "error",
              "chars": len(str(s.get("summary") or "")),
              "output": str(s.get("summary") or "")[:2000]}
             for s in (total.get("steps") or [])]
    snapshot = {
        "schema": "meta_dgtf.super_agent.route_kernel.v1",
        "run_id": run_id, "task": task, "mode": "state",
        "route": list(out.get("chain_order") or route),
        "status": status, "answer": answer,
        "lanes": lanes,
        "review": {"text": review_text, "negative": negative,
                   "review_repairs": 0},
        "state_machine": out.get("state_machine") or {},
        "executed": list(syn.get("executed") or []),
        "skipped": list(syn.get("skipped") or []),
        "cached": False,
    }
    emit({"type": "review", "text": review_text, "negative": negative})
    p = Path(out_dir) / (run_id + ".json")
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(snapshot, ensure_ascii=False, indent=1),
                 encoding="utf-8")
    snapshot["saved"] = str(p)
    return snapshot


def run_route_kernel(task, root=".", out_dir="runs/v2main", mode="state",
                     emit=None, permission="read-only", max_steps=8,
                     max_tokens=0, max_wall=0.0, route=None,
                     policy="dialectic", checkpoint_file=""):
    """Run one of two switchable routing kernels and return one snapshot."""
    task = str(task or "").strip()
    root = Path(root)
    out_dir = Path(out_dir)
    emit = emit or (lambda ev: None)
    if not task:
        raise ValueError("task_required")
    if str(mode).lower() == "fixed":
        return _run_fixed(task, root, out_dir, emit)
    return _run_state(task, root, out_dir, emit, permission=permission,
                      max_steps=max_steps, max_tokens=max_tokens,
                      max_wall=max_wall, route=route, policy=policy,
                      checkpoint_file=checkpoint_file)
