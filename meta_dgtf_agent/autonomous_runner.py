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
ENGINE = HERE / "_engine"
if not (ENGINE / "dgtf_v2").is_dir():
    ENGINE = ROOT / "dgtf_engine"
for _p in (str(ROOT),):
    if _p not in sys.path:
        sys.path.append(_p)
# B's V2 path is added only inside the legacy backend=v2 branch.


def emit(ev):
    try:
        sys.stdout.write(json.dumps(ev, ensure_ascii=False) + "\n")
        sys.stdout.flush()
    except Exception:  # noqa: BLE001
        pass


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--task", required=True)
    ap.add_argument("--backend", choices=("dry", "v2", "v2main"), default="dry")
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
            from meta_dgtf_agent.v2_chain_runner import run_auto_chain
            from meta_dgtf_agent.llm import OpenAICompatibleClient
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

            _base = (os.getenv("DGTF_V2MAIN_LLM_BASE_URL")
                     or os.getenv("DGTF_BASE_URL")
                     or ("https://api.deepseek.com/v1"
                         if os.getenv("DEEPSEEK_API_KEY")
                         else "http://127.0.0.1:8773/v1"))
            _model = (os.getenv("DGTF_V2MAIN_LLM_MODEL")
                      or ("deepseek-chat" if os.getenv("DEEPSEEK_API_KEY") else "local"))
            _llm = OpenAICompatibleClient(base_url=_base, model=_model)
            snap, path = run_auto_chain(args.task, ROOT,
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
        from dgtf_v2.runtime import V2LLM, V2WebClient
        config = {
            "api": {"timeout": 120, "max_retries": 1,
                    "default_model": (args.model or "deepseek-flash")},
            "web_search": {"enabled": True, "backend": "deepseek",
                           "timeout_seconds": 25},
            "scheduler": {"v2": {"prompt_chain": False, "layer_internal": False}},
            "actions": {"all_v2": False},
            "runtime": {"web": "off", "thinking": "off"},
        }
        env_root = Path(os.getenv("DGTF_ENV_ROOT") or ROOT)
        llm = V2LLM(config, root=env_root,
                    thinking=("enabled" if (args.thinking == "on"
                                        and args.model == "deepseek-reasoner")
                          else "disabled"))
        web = V2WebClient(config, llm, root=env_root)
        approval_fn = None
        if str(args.permission) == "approval":
            def approval_fn(tool, tool_args):
                import time as _t
                aid = "ap-" + str(_t.time_ns())
                emit({"type": "approval_required", "approval_id": aid,
                      "tool": tool, "args": tool_args})
                line = ""
                try:
                    line = sys.stdin.readline()
                except Exception:  # noqa: BLE001
                    line = ""
                ok = False
                if line.strip():
                    try:
                        d = json.loads(line)
                        ok = bool(d.get("approve")) and (
                            not d.get("approval_id") or d.get("approval_id") == aid)
                    except Exception:  # noqa: BLE001
                        ok = False
                emit({"type": "approval_result", "approval_id": aid,
                      "approved": ok, "tool": tool})
                return ok
        from meta_dgtf_agent.mcp_client import build_external_tools, load_mcp_servers
        def _mcp_sampling(prompt):
            try:
                _r = llm.chat([
                    {"role": "system", "content": "你是 MCP 采样助手，只回答被请求的内容。"},
                    {"role": "user", "content": str(prompt)[:4000]},
                ], temperature=0.1, max_tokens=500)
                return str(getattr(_r, "content", "") or "")
            except Exception as _exc:  # noqa: BLE001
                return "sampling_error: %s: %s" % (type(_exc).__name__, _exc)
        def _mcp_elicit(params):
            _msg = str((params or {}).get("message") or "")[:1000]
            if os.getenv("DGTF_ELICIT_INTERACTIVE") == "1":
                _eid = uuid.uuid4().hex[:12]
                emit({"type": "elicitation_required", "elicit_id": _eid,
                      "message": _msg,
                      "requested_schema": (params or {}).get("requestedSchema") or {}})
                try:
                    while True:
                        _line = sys.stdin.readline()
                        if not _line:
                            break
                        try:
                            _d = json.loads(_line)
                        except Exception:
                            continue
                        if str(_d.get("elicit_id") or "") != _eid:
                            continue
                        if _d.get("action") == "accept":
                            return {"action": "accept",
                                    "content": _d.get("content") or {}}
                        return {"action": "decline"}
                except Exception:
                    pass
                return {"action": "decline", "error": "elicitation_timeout"}
            emit({"type": "elicitation", "message": _msg, "declined": True})
            return {"action": "decline"}
        if args.mcp_config:
            try:
                servers = load_mcp_servers(args.mcp_config)
                external_tools, mcp_clients = build_external_tools(
                    servers, sampling_fn=_mcp_sampling, elicit_fn=_mcp_elicit)
                emit({"type": "mcp", "servers": list(servers),
                      "tools": list(external_tools)})
            except Exception as _exc:  # noqa: BLE001
                emit({"type": "error", "error": "mcp init: %s: %s" % (
                    type(_exc).__name__, _exc)})
        instructions = os.getenv("DGTF_AGENT_INSTRUCTIONS", "")
        history = []
        memory = ""
        if args.history_file and Path(args.history_file).is_file():
            try:
                _h = json.loads(Path(args.history_file).read_text(encoding="utf-8"))
                if isinstance(_h, dict):
                    history = list(_h.get("history") or [])
                    memory = str(_h.get("memory") or "")
                else:
                    history = list(_h or [])
            except Exception:  # noqa: BLE001
                history = []
        run_autonomous(args.task, llm, ROOT, emit,
                       permission=args.permission,
                       max_steps=args.max_steps,
                       max_tokens=args.max_tokens,
                       max_wall_seconds=args.max_wall,
                       max_tool_steps=args.max_tool_steps,
                       history=history, memory=memory,
                       external_tools=external_tools,
                       model=(args.model or "deepseek-flash"),
                       backup_dir=args.backup_dir,
                       instructions=instructions,
                       checkpoint_path=args.checkpoint_file,
                       resume=bool(args.resume),
                       self_review=(not args.no_review),
                       search_fn=lambda q: web.search(q, max_n=5),
                       approval_fn=approval_fn)
        for _c in mcp_clients:
            try: _c.close()
            except Exception: pass
        return 0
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
