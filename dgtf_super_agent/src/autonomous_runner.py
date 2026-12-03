# -*- coding: utf-8 -*-
"""Super Agent 11-layer runner (replaces the old route_kernel subprocess).

Kept as a subprocess entry because App workers/queue call it by path.
Emits JSONL events on stdout and a final JSON object.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))


def emit(event: dict) -> None:
    try:
        sys.stdout.write(json.dumps(event, ensure_ascii=False) + "\n")
        sys.stdout.flush()
    except Exception:
        pass


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Meta-DGTF Super Agent 11-layer runner")
    ap.add_argument("--task", required=True)
    ap.add_argument("--backend", default="dgtf_super_agent")
    ap.add_argument("--session-id", default="")
    ap.add_argument("--run-id", default="")
    ap.add_argument("--engine", default="auto")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--max-steps", type=int, default=16)
    ap.add_argument("--max-tokens", type=int, default=0)
    ap.add_argument("--max-wall", type=float, default=0.0)
    ap.add_argument("--rounds", type=int, default=1)
    ap.add_argument("--permission", default="workspace-write")
    ap.add_argument("--json-out", default="")
    ap.add_argument("--instructions", default="")
    ap.add_argument("--history-file", default="")
    ap.add_argument("--reply-style", default="natural")
    a, _unknown = ap.parse_known_args(argv)
    task = str(a.task or "").strip()
    if not task:
        print(json.dumps({"ok": False, "error": "task_required"}, ensure_ascii=False))
        return 2
    try:
        from dgtf_super_agent.src import dgtf_arch
        from dgtf_super_agent.src.backend_impls import build_registry
        _dry = bool(a.dry_run) or str(a.backend or "").lower() == "dry"
        ctx = {"root": str(ROOT),
               "engine": ("backend_chain" if _dry else str(a.engine or "auto")),
               "dry_run": _dry,
               "session_id": str(a.session_id or "cli"),
               "dry_run": bool(a.dry_run),
               "permission": str(a.permission or "workspace-write"),
               "max_steps": int(a.max_steps or 16),
               "max_tokens": int(a.max_tokens or 0),
               "max_wall": float(a.max_wall or 0.0),
               "rounds": int(a.rounds or 1),
               "system_extra": str(a.instructions or "")[:4000],
               "reply_style": str(a.reply_style or "natural")}
        # ★ 2026-12-03：多轮会话历史真正注入（此前 --history-file 被忽略，
        #   SA 每轮都像失忆，还会把上一轮技术长文当上下文续写）。
        _hist = []
        _mem = ""
        if a.history_file:
            try:
                _payload = json.loads(Path(str(a.history_file)).read_text(
                    encoding="utf-8"))
                _rows = (_payload.get("history") if isinstance(_payload, dict)
                         else _payload) or []
                for _it in _rows:
                    if not isinstance(_it, dict):
                        continue
                    _t = str(_it.get("task") or "").strip()
                    _f = str(_it.get("final") or "").strip()
                    if _t:
                        _hist.append({"role": "user", "content": _t[:4000]})
                    if _f:
                        _hist.append({"role": "assistant",
                                      "content": _f[:4000]})
                if isinstance(_payload, dict):
                    _mem = str(_payload.get("memory") or "")
            except Exception:
                _hist, _mem = [], ""
        ctx["history"] = _hist
        ctx["memory"] = _mem
        if _dry:
            ctx["needs_tools"] = False
        # ★ 2026-12-03：墙钟看门狗——子进程里任何环节卡住（工具/模型/网络）
        #   都会在 max_wall 后强制结束，并给 App 一个明确的 final/done，
        #   避免整条对话链路无限等待。
        import os as _os
        import threading as _th
        import time as _time
        _wall = float(a.max_wall or 0) or 300.0
        def _watchdog():
            _time.sleep(max(20.0, _wall + 5.0))
            try:
                emit({"type": "error", "error": "wall_timeout",
                      "timeout_s": _wall})
                emit({"type": "final",
                      "text": "这次任务超过 %d 秒还没完成，已中止。"
                              "可以把任务拆小一点再试。" % int(_wall),
                      "executed": []})
                emit({"type": "done", "ok": False, "status": "timeout"})
                sys.stdout.flush()
            except Exception:
                pass
            _os._exit(0)
        _th.Thread(target=_watchdog, daemon=True).start()
        emit({"type": "start", "task": task, "backend": a.backend,
              "engine": ctx["engine"], "root": str(ROOT)})
        if _dry:
            emit({"type": "tool_call", "tool": "workspace",
                  "ok": True, "dry_run": True})
        out = dgtf_arch.run(task, ctx=ctx,
                            registry=build_registry(ctx), root=ROOT,
                            emit=emit)
        out["ok"] = bool(out.get("ok"))
        _ans = str(out.get("answer") or "")
        if _dry:
            _ans = "dry Super Agent: " + task[:500]
            out["answer"] = _ans
            out["ok"] = True
        emit({"type": "final", "text": _ans,
              "executed": [str((x or {}).get("id"))
                           for x in ((out.get("arch") or {}).get("layers") or [])
                           if isinstance(x, dict)]})
        emit({"type": "done", "ok": bool(out.get("ok")),
              "status": "done" if out.get("ok") else "error"})
        print(json.dumps(out, ensure_ascii=False))
        # ★ 2026-12-03：必须强制退出。dgtf_arch 内部可能有非 daemon 线程，
        #   final/done 发出后进程不退出，App 会一直等 EOF，表现为整条链路卡死。
        try:
            sys.stdout.flush()
            sys.stderr.flush()
        except Exception:
            pass
        import os as _os2
        _os2._exit(0 if out.get("ok") else 1)
        if a.json_out:
            p = Path(a.json_out)
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(json.dumps(out, ensure_ascii=False, indent=1),
                         encoding="utf-8")
        return 0 if out.get("ok") else 1
    except Exception as exc:  # noqa: BLE001
        emit({"type": "error", "error": "%s: %s" % (type(exc).__name__, exc)})
        print(json.dumps({"ok": False,
                          "error": "%s: %s" % (type(exc).__name__, str(exc)[:300])},
                         ensure_ascii=False))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())