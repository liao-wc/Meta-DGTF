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
ROOT = HERE.parent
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
    ap.add_argument("--backend", choices=("dry", "v2main"), default="dry")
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
    args = ap.parse_args()
    external_tools, mcp_clients = {}, []
    try:
        from meta_dgtf_agent.autonomous import run_autonomous, run_dry, WorkspaceTools
        if args.backend == "v2main":
            from meta_dgtf_agent.v2_chain_runner import run_workspace_chain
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
                                        llm=_llm, emit=_chain_emit)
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
        if str(ENGINE) not in sys.path:
            sys.path.insert(0, str(ENGINE))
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
