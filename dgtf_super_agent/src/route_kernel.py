"""Unified route kernel with switchable route policies.

- StatePolicy: TeamStateMachine + StatefulChainTeam (default)
- FixedPolicy: SuperAgentV2MainChain / v2main fixed four lanes

The unified kernel owns the policy contract and the fallback state -> fixed.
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


class RoutePolicy:
    """Minimal policy contract used by the unified kernel."""

    name = "base"

    def __init__(self, task, root, out_dir, emit):
        self.task = str(task or "")
        self.root = Path(root)
        self.out_dir = Path(out_dir)
        self.emit = emit or (lambda ev: None)

    def run(self):
        raise NotImplementedError


class FixedPolicy(RoutePolicy):
    name = "fixed"

    def run(self):
        from .v2_chain_runner import run_workspace_chain

        def chain_emit(ev):
            typ = str(ev.get("type") or "")
            phase = str(ev.get("phase") or "")
            data = ev.get("data") or {}
            if typ == "layer_done":
                _emit_tools(self.emit, phase, data.get("tool_details") or [])
                self.emit({"type": "phase", "phase": phase, "status": "done",
                           "summary": "固定主链 %s 完成，%d 字" % (
                               phase, data.get("chars") or 0)})
            elif typ == "review":
                self.emit({"type": "review",
                           "text": str(data.get("text") or "")[:1000],
                           "negative": data.get("negative")})

        snap, path = run_workspace_chain(self.task, self.root, self.out_dir,
                                          emit=chain_emit)
        return {
            "schema": "meta_dgtf.super_agent.route_kernel.v1",
            "run_id": snap.get("run_id") or ("route-" + uuid.uuid4().hex[:10]),
            "task": self.task, "mode": "fixed", "policy": self.name,
            "route_name": "fixed",
            "route_path": ["fixed"], "subroute": "",
            "route": ["0", "1", "both", "all"],
            "status": snap.get("status") or "done",
            "answer": str(snap.get("answer") or ""),
            "lanes": snap.get("lanes") or [],
            "review": snap.get("review") or {},
            "state_machine": {},
            "cached": bool(snap.get("cached")),
            "saved": str(path),
        }


class StatePolicy(RoutePolicy):
    name = "state"

    def __init__(self, task, root, out_dir, emit, permission="read-only",
                 max_steps=8, max_tokens=0, max_wall=0.0, route=None,
                 policy="dialectic", checkpoint_file="",
                 outer_rounds=1, layer_spiral_rounds=1):
        super().__init__(task, root, out_dir, emit)
        self.permission = permission
        self.max_steps = max_steps
        self.max_tokens = max_tokens
        self.max_wall = max_wall
        self.route = list(route or ("0", "1", "both", "all"))
        self.policy = policy
        self.checkpoint_file = checkpoint_file
        self.outer_rounds = max(1, int(outer_rounds or 1))
        self.layer_spiral_rounds = max(1, int(layer_spiral_rounds or 1))

    def run(self):
        from .team import StatefulChainTeam

        route = self.route
        policy = self
        workspace = make_workspace_executor(self.root, permission=self.permission)

        class _LaneExecutor:
            def __init__(self, lane):
                self.lane = lane

            def execute(self, step, state):
                lane = self.lane
                outputs = []
                all_tools = []
                ok = True
                for _spiral in range(max(1, policy.layer_spiral_rounds)):
                    raw = workspace(lane, {"task": getattr(state.goal, "question", "")})
                    _emit_tools(policy.emit, lane, raw.get("tool_details") or [])
                    if str(raw.get("status") or "done") != "done":
                        ok = False
                    text = str(raw.get("output") or "").strip()
                    if text and text not in outputs:
                        outputs.append(text)
                    all_tools.extend(raw.get("tool_details") or [])
                data = {"tool_details": all_tools,
                        "layer_spiral_rounds": policy.layer_spiral_rounds,
                        "candidates": 1 if lane == "0" else 0,
                        "answers": 1 if lane == "1" else 0,
                        "threads": 1 if lane == "both" else 0,
                        "actions": 1 if lane == "all" else 0}
                if lane == "0":
                    data["tension"] = True
                if lane == "1":
                    data["decision"] = True
                if lane == "all" and policy.outer_rounds >= 1:
                    # 状态机子路线：all 层结束后压入一个 0 层复核子帧
                    data["subroute"] = ["0"]
                    data["subroute_why"] = "all层触发子路线复核"
                    policy.emit({"type": "text",
                                 "text": "子路线入栈：0（父帧 frame-0）"})
                return StepResult(step_id=lane, ok=ok,
                                  summary="\n\n".join(outputs),
                                  data=data)

        def on_step(kind, step, state, **kw):
            phase = str(step.step_id)
            if str(kind) == "start":
                self.emit({"type": "phase", "phase": phase, "status": "start",
                           "title": str(getattr(step, "title", "") or "")})
            else:
                res = kw.get("result")
                self.emit({"type": "phase", "phase": phase, "status": "done",
                           "summary": str(getattr(res, "summary", "") or "")[:500]})

        team = StatefulChainTeam(
            {lane: _LaneExecutor(lane) for lane in route},
            route=route, target_route=route,
            rounds=max(1, int(self.outer_rounds or 1)),
            max_steps=max(4, int(self.max_steps or 8)),
            max_tokens=max(0, int(self.max_tokens or 0)),
            max_wall_seconds=max(0.0, float(self.max_wall or 0)),
            checkpoint_path=(Path(self.checkpoint_file)
                             if self.checkpoint_file else None),
            policy=str(self.policy or "dialectic"), on_step=on_step)
        out = team.run(self.task)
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
            "run_id": run_id, "task": self.task, "mode": "state",
            "policy": self.name, "route_name": "state",
            "route_path": ["state"], "subroute": "",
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
        self.emit({"type": "review", "text": review_text, "negative": negative})
        p = self.out_dir / (run_id + ".json")
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(snapshot, ensure_ascii=False, indent=1),
                     encoding="utf-8")
        snapshot["saved"] = str(p)
        return snapshot


class StateRoute(StatePolicy):
    """Default route: Team state machine with state-driven subroutes."""
    name = "state"
    subroutes = {}  # filled below


class FixedRoute(FixedPolicy):
    """Fallback route: fixed four lanes."""
    name = "fixed"


ROUTES = {"state": StateRoute, "fixed": FixedRoute}
StateRoute.subroutes = {"fixed": FixedRoute}


def _fixed_subroute_reason(task, snap):
    """State-driven choice of fixed as a subroute (not only fallback)."""
    if any(k in str(task or "") for k in ("固定四层", "固定路线", "全路线",
                                          "完整四层", "全四层", "all lanes")):
        return "explicit_fixed_route"
    skipped = [str(x) for x in (snap.get("skipped") or [])]
    if "both" in skipped or "all" in skipped:
        return "state_skipped_lanes"
    if _needs_fallback(snap):
        return "state_incomplete"
    return ""




def _needs_fallback(snap):
    if not snap:
        return True
    if not str(snap.get("answer") or "").strip():
        return True
    if str(snap.get("status") or "") not in ("done",):
        return True
    review = snap.get("review") or {}
    return bool(review.get("negative"))


def run_route_kernel(task, root=".", out_dir="runs/v2main", mode="state",
                     emit=None, permission="read-only", max_steps=8,
                     max_tokens=0, max_wall=0.0, route=None,
                     policy="dialectic", checkpoint_file="",
                     fallback=True, route_name=None,
                     outer_rounds=1, layer_spiral_rounds=1):
    """Run a route inside mate_dgtf_super_agent.

    Routes:
      state  -> StateRoute (default)
      fixed  -> FixedRoute (fallback / explicit)
    """
    emit = emit or (lambda ev: None)
    if not str(task or "").strip():
        raise ValueError("task_required")
    requested = str(route_name or mode or "state").lower()
    if requested == "v2main":
        requested = "fixed"
    if requested == "team":
        requested = "state"
    if requested not in ROUTES:
        requested = "state"
    if requested == "fixed":
        return ROUTES["fixed"](task, root, out_dir, emit).run()
    primary = ROUTES["state"](task, root, out_dir, emit,
                              permission=permission, max_steps=max_steps,
                              max_tokens=max_tokens, max_wall=max_wall,
                              route=route, policy=policy,
                              checkpoint_file=checkpoint_file,
                              outer_rounds=outer_rounds,
                              layer_spiral_rounds=layer_spiral_rounds)
    snap = primary.run()
    reason = _fixed_subroute_reason(task, snap)
    if reason and (fallback or reason == "explicit_fixed_route"):
        emit({"type": "subroute", "from": "state", "to": "fixed",
              "reason": reason,
              "text": "状态驱动子路线：state → fixed（" + reason + "）"})
        fixed = ROUTES["fixed"](task, root, out_dir, emit).run()
        fixed["route_path"] = ["state", "fixed"]
        fixed["subroute"] = "fixed"
        fixed["subroute_reason"] = reason
        if reason == "state_incomplete":
            fixed["fallback_from"] = "state"
        fixed["primary_status"] = snap.get("status")
        fixed["primary_answer"] = snap.get("answer") or ""
        snap = fixed
    else:
        snap["route_path"] = snap.get("route_path") or ["state"]
        snap["subroute"] = snap.get("subroute") or ""
    return snap
