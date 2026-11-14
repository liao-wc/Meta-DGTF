#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Free disk by deleting oldest worker worktrees (safe runtime artifacts).

Keeps result.json/patch/merge in worker dirs; only removes the per-worker
git worktree copy. Stops when target free space is reached.
"""
import argparse
import json
import shutil
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WORKERS = ROOT / "dgtf_memory" / "super_agent_workers"
MANIFEST = ROOT / "dgtf_memory" / "worktree_cleanup_manifest.jsonl"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--target-free-gb", type=float, default=30.0)
    ap.add_argument("--max-remove", type=int, default=0)
    args = ap.parse_args()
    free0 = shutil.disk_usage(WORKERS).free
    rows = []
    for e in WORKERS.iterdir():
        wt = e / "worktree"
        if wt.is_dir():
            try:
                rows.append((e.stat().st_mtime, e.name, wt))
            except OSError:
                pass
    rows.sort()
    removed = []
    for mtime, name, wt in rows:
        if shutil.disk_usage(WORKERS).free >= args.target_free_gb * 1024**3:
            break
        if args.max_remove and len(removed) >= args.max_remove:
            break
        if not args.apply:
            removed.append(name)
            continue
        try:
            shutil.rmtree(wt)
            removed.append(name)
            with MANIFEST.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps({"name": name, "mtime": mtime,
                                     "ts": time.time()}) + "\n")
        except Exception:
            pass
    free1 = shutil.disk_usage(WORKERS).free
    print(json.dumps({
        "apply": args.apply,
        "free_before_gb": round(free0 / 1024**3, 2),
        "free_after_gb": round(free1 / 1024**3, 2),
        "removed": len(removed),
        "sample": removed[:8]}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
