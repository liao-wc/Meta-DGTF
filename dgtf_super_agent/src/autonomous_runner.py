# -*- coding: utf-8 -*-
"""App 侧通用自主 Agent 子进程：NDJSON 事件流。"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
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
    ap.add_argument("--backend", choices=("dry", "dgtf_super_agent", "unified", "team", "v2main"), default="dgtf_super_agent")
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
    ap.add_argument("--outer-rounds", type=int, default=1)
    ap.add_argument("--layer-spiral-rounds", type=int, default=1)
    ap.add_argument("--layer-retrieval", default="auto")
    ap.add_argument("--auto-max-rounds", type=int, default=4)
    ap.add_argument("--retrieval-items", type=int, default=3)
    ap.add_argument("--retrieval-ttl-hours", type=int, default=24)
    ap.add_argument("--retrieval-retries", type=int, default=2)
    ap.add_argument("--session-id", default="")
    ap.add_argument("--memory-items", type=int, default=10)
    ap.add_argument("--memory-chars", type=int, default=1200)
    ap.add_argument("--memory-channels", default="content,context,self")
    ap.add_argument("--actions-decompose", dest="actions_decompose", action="store_true", default=True)
    ap.add_argument("--no-actions-decompose", dest="actions_decompose", action="store_false")
    ap.add_argument("--actions-early-solve", dest="actions_early_solve", action="store_true", default=True)
    ap.add_argument("--no-actions-early-solve", dest="actions_early_solve", action="store_false")
    ap.add_argument("--convergence-window", type=int, default=2)
    ap.add_argument("--web-domain-tiers", default="")
    ap.add_argument("--dgtf-engine-bridge", dest="dgtf_engine_bridge", action="store_true", default=True)
    ap.add_argument("--no-dgtf-engine-bridge", dest="dgtf_engine_bridge", action="store_false")
    ap.add_argument("--all-on-profile", dest="all_on_profile", action="store_true", default=True)
    ap.add_argument("--no-all-on-profile", dest="all_on_profile", action="store_false")
    ap.add_argument("--production-engine", dest="production_engine", action="store_true", default=True)
    ap.add_argument("--no-production-engine", dest="production_engine", action="store_false")
    ap.add_argument("--long-term-memory", dest="long_term_memory", action="store_true", default=True)
    ap.add_argument("--no-long-term-memory", dest="long_term_memory", action="store_false")
    ap.add_argument("--self-feedback", dest="self_feedback", action="store_true", default=True)
    ap.add_argument("--no-self-feedback", dest="self_feedback", action="store_false")
    ap.add_argument("--answer-llm", dest="answer_llm", action="store_true", default=True)
    ap.add_argument("--no-answer-llm", dest="answer_llm", action="store_false")
    ap.add_argument("--llm-base-url", default="http://127.0.0.1:8773/v1")
    ap.add_argument("--llm-model", default="local")
    ap.add_argument("--autonomy-enabled", dest="autonomy_enabled", action="store_true", default=True)
    ap.add_argument("--no-autonomy-enabled", dest="autonomy_enabled", action="store_false")
    ap.add_argument("--remote-enabled", dest="remote_enabled", action="store_true", default=False)
    ap.add_argument("--no-remote-enabled", dest="remote_enabled", action="store_false")
    ap.add_argument("--remote-base-url", default="https://api.deepseek.com/v1")
    ap.add_argument("--remote-model", default="deepseek-chat")
    ap.add_argument("--remote-key-env", default="Super_Agent_API_KEY")
    ap.add_argument("--advanced-auto", dest="advanced_auto", action="store_true", default=True)
    ap.add_argument("--no-advanced-auto", dest="advanced_auto", action="store_false")
    args = ap.parse_args()
    external_tools, mcp_clients = {}, []
    try:
        from dgtf_super_agent.src.autonomous import run_autonomous, run_dry, WorkspaceTools
        if args.backend in ("dgtf_super_agent", "unified", "team", "v2main"):
            from dgtf_super_agent.src.route_kernel import run_route_kernel
            mode = "fixed" if args.backend == "v2main" else "state"
            route = [x.strip() for x in str(args.team_route or "").split(",")
                     if x.strip()]
            route = route or ["0", "1", "both", "all"]
            emit({"type": "start", "task": args.task,
                  "backend": args.backend, "route_mode": mode,
                  "permission": args.permission, "root": str(ROOT),
                  "model": "workspace", "subagents": 4})
            snap = run_route_kernel(
                args.task, ROOT, ROOT / "runs" / "v2main",
                mode=mode, emit=emit, permission=args.permission,
                max_steps=args.max_steps, max_tokens=args.max_tokens,
                max_wall=args.max_wall, route=route,
                policy=str(args.team_policy or "dialectic"),
                checkpoint_file=args.checkpoint_file,
                outer_rounds=max(0, int(args.outer_rounds or 0)),
                layer_spiral_rounds=max(0, int(args.layer_spiral_rounds or 0)),
                layer_retrieval=args.layer_retrieval,
                auto_max_rounds=max(1, int(args.auto_max_rounds or 4)),
                retrieval_items=max(1, int(args.retrieval_items or 3)),
                retrieval_ttl_hours=max(1, int(args.retrieval_ttl_hours or 24)),
                retrieval_retries=max(0, int(args.retrieval_retries or 2)),
                session_id=args.session_id,
                memory_items=max(1, int(args.memory_items or 10)),
                memory_chars=max(200, int(args.memory_chars or 1200)),
                memory_channels=args.memory_channels,
                actions_decompose=bool(args.actions_decompose),
                actions_early_solve=bool(args.actions_early_solve),
                convergence_window=max(1, int(args.convergence_window or 2)),
                web_domain_tiers=args.web_domain_tiers,
                engine_bridge=bool(args.dgtf_engine_bridge),
                all_on_profile=bool(args.all_on_profile),
                production_engine=bool(args.production_engine),
                resume=bool(args.resume),
                mcp_config=args.mcp_config,
                long_term_memory=bool(args.long_term_memory),
                self_feedback=bool(args.self_feedback),
                answer_llm=bool(args.answer_llm),
                llm_base_url=str(args.llm_base_url or ""),
                llm_model=str(args.llm_model or ""),
                autonomy_enabled=bool(args.autonomy_enabled),
                remote_enabled=bool(args.remote_enabled),
                remote_base_url=str(args.remote_base_url or ""),
                remote_model=str(args.remote_model or ""),
                remote_key_env=str(args.remote_key_env or "Super_Agent_API_KEY"),
                advanced_auto=bool(args.advanced_auto))
            status = str(snap.get("status") or "done")
            _ans = str(snap.get("answer") or "")
            emit({"type": "process_done"})
            _chunks = max(1, (len(_ans) + 11) // 12)
            _delay = min(0.02, 2.5 / _chunks)
            for _i in range(0, len(_ans), 12):
                emit({"type": "delta", "text": _ans[_i:_i + 12],
                      "offset": _i})
                time.sleep(_delay)
            emit({"type": "final", "text": _ans,
                  "status": status,
                  "stop_reason": "route_" + mode + "_done",
                  "executed": list(snap.get("executed") or []),
                  "skipped": list(snap.get("skipped") or [])})
            emit({"type": "done", "ok": status == "done", "status": status,
                  "run_id": snap.get("run_id") or "",
                  "saved": snap.get("saved") or "",
                  "route_mode": mode,
                  "executed": list(snap.get("executed") or []),
                  "skipped": list(snap.get("skipped") or []),
                  "review_repairs": 0, "tokens": 0, "calls": 0,
                  "backend": args.backend})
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
