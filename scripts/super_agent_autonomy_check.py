# -*- coding: utf-8 -*-
"""Lightweight local autonomy check over the 11-layer pipeline (no paid API)."""
import argparse
import json
import os
import tempfile
import time
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def run_one(task: str, max_wall: float = 60.0, remote: bool = False) -> dict:
    from dgtf_super_agent.src import dgtf_arch
    from dgtf_super_agent.src.backend_impls import build_registry
    ctx = {"root": str(ROOT), "engine": "auto", "session_id": "autonomy-check",
           "permission": "read-only", "max_wall": float(max_wall),
           "allow_remote": bool(remote)}
    try:
        out = dgtf_arch.run(task, ctx=ctx, registry=build_registry(ctx),
                            root=Path(tempfile.mkdtemp(prefix="sa_autonomy_")))
        arch = out.get("arch") or {}
        route = [str(x.get("id") if isinstance(x, dict) else x)
                 for x in (arch.get("layers") or [])]
        return {"status": "done" if out.get("ok") else "error",
                "answer": str(out.get("answer") or ""),
                "route_path": route,
                "ok": bool(out.get("ok")),
                "stop_reason": str(out.get("stop_reason") or "")}
    except Exception as exc:  # noqa: BLE001
        return {"status": "error", "answer": "", "route_path": [],
                "ok": False, "stop_reason": "%s: %s" % (
                    type(exc).__name__, str(exc)[:200])}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json-out", default="docs/super_agent_autonomy_latest.json")
    ap.add_argument("--remote", action="store_true")
    ap.add_argument("--max-wall", type=float, default=60.0)
    args = ap.parse_args()
    cases = [
        ("identity", "你是谁"),
        ("arithmetic", "1+1等于几？"),
        ("workspace", "检查工作区"),
        ("local_qa", "法国首都是哪里"),
    ]
    rows = []
    for name, task, *_ in cases:
        t = time.time()
        snap = run_one(task, args.max_wall, args.remote)
        rows.append({"name": name, "task": task,
                     "route": "/".join(snap.get("route_path") or []),
                     "status": snap.get("status"), "ok": bool(snap.get("ok")),
                     "answer": str(snap.get("answer") or "")[:300],
                     "stop_reason": snap.get("stop_reason", ""),
                     "wall_s": round(time.time() - t, 2)})
    out = {"schema": "meta_dgtf.super_agent.autonomy_check.v1",
           "ok": True, "rows": rows,
           "passed": sum(1 for r in rows if r["ok"]), "total": len(rows)}
    p = ROOT / args.json_out
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
