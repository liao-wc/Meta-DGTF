# -*- coding: utf-8 -*-
"""Background worker that runs fully autonomous Super Agent missions."""
from __future__ import annotations

import argparse
import os
import sys
import time
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--interval", type=float, default=2.0)
    ap.add_argument("--once", action="store_true")
    a = ap.parse_args()
    try:
        from dgtf_app.agent_console import _load_v2main_env
        _load_v2main_env()
    except Exception:
        pass
    from dgtf_super_agent.src.mission import (claim_next, add_step, update,
                                              finish, list_missions)
    from dgtf_super_agent.src.route_kernel import run_route_kernel

    pidfile = ROOT / "dgtf_memory" / "mission_worker.pid"
    pidfile.parent.mkdir(parents=True, exist_ok=True)
    pidfile.write_text(str(os.getpid()), encoding="utf-8")
    remote = bool(os.getenv("DEEPSEEK_API_KEY"))
    while True:
        row = claim_next(ROOT)
        if not row:
            if a.once:
                break
            time.sleep(max(0.5, a.interval))
            continue
        mid = row["id"]
        add_step(ROOT, mid, "claim", "running",
                 "第 %s 次尝试" % row.get("attempts"))
        out = ROOT / "runs" / "v2main" / "missions" / mid
        out.mkdir(parents=True, exist_ok=True)
        events = []
        try:
            snap = run_route_kernel(
                row["goal"], ROOT, out, mode="state",
                emit=lambda ev: events.append(ev), fallback=True,
                permission=row.get("permission") or "read-only",
                max_wall=float(row.get("max_wall") or 180),
                autonomy_enabled=True, auto_retry=True,
                remote_enabled=remote,
                remote_base_url="https://api.deepseek.com/v1",
                remote_model="deepseek-chat",
                remote_key_env="DEEPSEEK_API_KEY")
            tools = [e.get("tool") for e in events
                     if e.get("type") == "tool_call"]
            route = "/".join(snap.get("route_path") or [])
            ans = str(snap.get("answer") or "")
            add_step(ROOT, mid, "execute", "done",
                     "route=%s tools=%s" % (route, ",".join(tools[:20])))
            if snap.get("status") == "done" and ans:
                finish(ROOT, mid, "done", result=ans)
            else:
                err = str(snap.get("error") or "mission_not_done")
                if int(row.get("attempts") or 0) < int(row.get("max_attempts") or 3):
                    update(ROOT, mid, status="queued", error=err)
                else:
                    finish(ROOT, mid, "failed", error=err)
        except Exception as exc:
            err = "%s: %s" % (type(exc).__name__, exc)
            add_step(ROOT, mid, "exception", "error", err + " | " + traceback.format_exc()[-1500:])
            if int(row.get("attempts") or 0) < int(row.get("max_attempts") or 3):
                update(ROOT, mid, status="queued", error=err)
            else:
                finish(ROOT, mid, "failed", error=err)
        if a.once:
            break
    try:
        pidfile.unlink()
    except Exception:
        pass


if __name__ == "__main__":
    main()
