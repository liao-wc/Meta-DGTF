"""Consume Super Agent queue tasks with the unified runner."""
import argparse
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from dgtf_super_agent.src.task_queue import TaskQueue  # noqa: E402

RUNNER = ROOT / "dgtf_super_agent" / "src" / "autonomous_runner.py"
QUEUE = ROOT / "dgtf_memory" / "super_agent_queue.json"


def run_one(q, row):
    cfg = dict(row.get("config") or {})
    cmd = [sys.executable, str(RUNNER), "--task", row.get("task") or "",
           "--backend", "dgtf_super_agent",
           "--permission", str(cfg.get("permission") or "read-only"),
           "--outer-rounds", str(cfg.get("outer_rounds") or 0),
           "--layer-spiral-rounds", str(cfg.get("layer_spiral_rounds") or 0),
           "--layer-retrieval", str(cfg.get("layer_retrieval") or "auto"),
           "--advanced-auto" if cfg.get("advanced_auto", True) else "--no-advanced-auto",
           "--dgtf-engine-bridge" if cfg.get("dgtf_engine_bridge", True) else "--no-dgtf-engine-bridge",
           "--long-term-memory" if cfg.get("long_term_memory", True) else "--no-long-term-memory",
           "--self-feedback" if cfg.get("self_feedback", True) else "--no-self-feedback"]
    proc = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True,
                          encoding="utf-8", errors="replace")
    out = (proc.stdout or "") + ("\n" + proc.stderr if proc.stderr else "")
    if proc.returncode == 0:
        q.complete(row["id"], out)
    else:
        q.fail(row["id"], out[-4000:])
    return proc.returncode


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--queue", default=str(QUEUE))
    ap.add_argument("--once", action="store_true")
    ap.add_argument("--interval", type=float, default=2.0)
    args = ap.parse_args()
    q = TaskQueue(args.queue)
    while True:
        try:
            q.recover_stale()
        except Exception:
            pass
        row = q.claim()
        if row:
            print("run", row["id"], flush=True)
            run_one(q, row)
            if args.once:
                break
        else:
            if args.once:
                break
            time.sleep(max(0.5, args.interval))


if __name__ == "__main__":
    main()
