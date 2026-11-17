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
               "rounds": int(a.rounds or 1)}
        if _dry:
            ctx["needs_tools"] = False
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