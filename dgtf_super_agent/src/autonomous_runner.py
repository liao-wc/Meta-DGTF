# -*- coding: utf-8 -*-
"""App 侧通用自主 Agent 子进程：NDJSON 事件流。"""
from __future__ import annotations

import argparse
import json
import os
import sys
import traceback
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
SUPER = HERE.parent
ROOT = SUPER.parent
if str(ROOT) not in sys.path:
    sys.path.append(str(ROOT))


def emit(ev):
    try:
        sys.stdout.write(json.dumps(ev, ensure_ascii=False) + "\n")
        sys.stdout.flush()
    except Exception:  # noqa: BLE001
        pass


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--task", required=True)
    ap.add_argument("--backend", choices=("dry", "v2main", "team"), default="v2main")
    ap.add_argument("--permission", default="workspace-write")
    ap.add_argument("--max-steps", type=int, default=8)
    ap.add_argument("--max-tool-steps", type=int, default=6)
    ap.add_argument("--max-tokens", type=int, default=0)
    ap.add_argument("--max-wall", type=float, default=0.0)
    ap.add_argument("--history-file", default="")
    ap.add_argument("--model", default="")
    ap.add_argument("--mcp-config", default="")
    ap.add_argument("--backup-dir", default="")
    ap.add_argument("--checkpoint-file", default="")
    ap.add_argument("--resume", action="store_true")
    ap.add_argument("--no-review", action="store_true")
    ap.add_argument("--thinking", choices=("off", "on"), default="off")
    ap.add_argument("--team-route", default="0,1,both,all")
    ap.add_argument("--team-policy", default="dialectic")
    args = ap.parse_args()
    external_tools, mcp_clients = {}, []
    try:
        from dgtf_super_agent.src.autonomous import run_autonomous, run_dry, WorkspaceTools
        if args.backend == "team":
            from dgtf_super_agent.src.team import StatefulChainTeam
            from dgtf_super_agent.src.v2_chain_tools import (
                make_workspace_executor, structural_review)
            from dgtf_super_agent.src.contracts import StepResult

            route = [x.strip() for x in str(args.team_route or "").split(",")
                     if x.strip()]
            route = route or ["0", "1", "both", "all"]
            emit({"type": "start", "task": args.task, "backend": "team",
                  "permission": args.permission, "root": str(ROOT),
                  "model": "workspace", "subagents": 4})
            workspace = make_workspace_executor(ROOT, permission=args.permission)

            class _WorkspacePhaseExecutor:
                def __init__(self, lane):
                    self.lane = lane

                def execute(self, step, state):
                    lane = self.lane
                    raw = workspace(lane, {"task": getattr(state.goal, "question", "")})
                    for td in (raw.get("tool_details") or []):
                        tool = str(td.get("tool") or "")
                        emit({"type": "tool_call", "phase": lane, "tool": tool,
                              "args": td.get("args") or {}})
                        emit({"type": "tool_result", "phase": lane, "tool": tool,
                              "ok": bool(td.get("ok", True)),
                              "output": str(td.get("summary") or "")[:1200]})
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
                                      summary=str(raw.get("output") or ""),
                                      data=data)

            execs = {lane: _WorkspacePhaseExecutor(lane) for lane in route}
            def _team_step(kind, step, state, **kw):
                phase = str(step.step_id)
                if str(kind) == "start":
                    emit({"type": "phase", "phase": phase, "status": "start",
                          "title": str(getattr(step, "title", "") or "")})
                else:
                    res = kw.get("result")
                    emit({"type": "phase", "phase": phase, "status": "done",
                          "summary": str(getattr(res, "summary", "") or "")[:500]})

            team = StatefulChainTeam(
                execs, route=route, target_route=route,
                rounds=1, max_steps=max(4, int(args.max_steps or 8)),
                max_tokens=max(0, int(args.max_tokens or 0)),
                max_wall_seconds=max(0.0, float(args.max_wall or 0)),
                checkpoint_path=(Path(args.checkpoint_file)
                                 if args.checkpoint_file else None),
                policy=str(args.team_policy or "dialectic"),
                on_step=_team_step)
            out = team.run(args.task, resume=bool(args.resume))
            total = out.get("total") or {}
            syn = out.get("synthesis") or {}
            _parts = []
            for _s in (total.get("steps") or []):
                _txt = str(_s.get("summary") or "").strip()
                if _txt and _txt not in _parts:
                    _parts.append(_txt)
            answer = "\n\n".join(_parts).strip() or str(
                syn.get("answer") or total.get("answer") or "").strip()
            status = str(total.get("status") or "done")
            review = structural_review(answer)
            emit({"type": "review", "text": review,
                  "negative": review.startswith("复核未通过")})
            emit({"type": "final", "text": answer, "status": status,
                  "stop_reason": total.get("stop_reason") or "",
                  "executed": list(syn.get("executed") or []),
                  "skipped": list(syn.get("skipped") or [])})
            emit({"type": "done", "ok": status == "done", "status": status,
                  "run_id": total.get("run_id") or "",
                  "executed": list(syn.get("executed") or []),
                  "skipped": list(syn.get("skipped") or []),
                  "review_repairs": 0, "tokens": 0, "calls": 0,
                  "backend": "team"})
            return 0
        if args.backend == "v2main":
            from dgtf_super_agent.src.v2_chain_runner import run_workspace_chain
            emit({"type": "start", "task": args.task, "backend": "v2main",
                  "phase": "0", "status": "team_start"})

            def _chain_emit(ev):
                typ = str(ev.get("type") or "")
                phase = str(ev.get("phase") or "")
                data = ev.get("data") or {}
                if typ == "layer_done":
                    for td in (data.get("tool_details") or []):
                        tool = str(td.get("tool") or "")
                        emit({"type": "tool_call", "phase": phase, "tool": tool,
                              "args": td.get("args") or {}})
                        emit({"type": "tool_result", "phase": phase, "tool": tool,
                              "ok": bool(td.get("ok", True)),
                              "output": str(td.get("summary") or "")[:300]})
                    emit({"type": "phase", "phase": phase,
                          "status": str(data.get("status") or ""),
                          "summary": "V2主链 %s 完成，%d 字" % (
                              phase, data.get("chars") or 0)})
                elif typ == "review":
                    emit({"type": "review", "text": str(data.get("text") or "")[:1000],
                          "negative": data.get("negative")})

            snap, path = run_workspace_chain(args.task, ROOT,
                                        ROOT / "runs" / "v2main",
                                        emit=_chain_emit)
            emit({"type": "final", "text": str(snap.get("answer") or ""),
                  "status": str(snap.get("status") or ""),
                  "stop_reason": "v2main_done", "executed": ["0", "1", "both", "all"]})
            emit({"type": "done", "ok": snap.get("status") == "done",
                  "status": snap.get("status"), "review_repairs": 0,
                  "run_id": snap.get("run_id"), "saved": str(path)})
            return 0
        if args.backend == "dry":
            run_dry(args.task, WorkspaceTools(ROOT, args.permission), emit)
            return 0
        emit({"type": "error",
              "error": "backend v2 removed: use v2main (standalone)"})
        emit({"type": "done", "ok": False, "status": "error"})
        return 1
    except Exception as exc:  # noqa: BLE001
        for _c in mcp_clients:
            try: _c.close()
            except Exception: pass
        traceback.print_exc(file=sys.stderr)
        emit({"type": "error", "error": "%s: %s" % (type(exc).__name__, exc)})
        emit({"type": "done", "ok": False, "status": "error"})
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
