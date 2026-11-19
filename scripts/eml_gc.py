#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""CLI: EML 归档 / GC（只归档，不删除 semantic）。"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from dgtf_super_agent.src.dgtf_arch.eml_maintenance import gc_memory  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=str(ROOT))
    ap.add_argument("--path", default="")
    ap.add_argument("--keep-days", type=float, default=0.0)
    ap.add_argument("--keep-last", type=int, default=500)
    ap.add_argument("--archive", default="")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--no-backup", action="store_true")
    ap.add_argument("--no-latest-per-key", action="store_true")
    ap.add_argument("--compact-semantic", action="store_true")
    a = ap.parse_args()
    path = Path(a.path) if a.path else (Path(a.root) / "dgtf_memory" / "native" / "memory.jsonl")
    out = gc_memory(path, keep_days=a.keep_days, keep_last=a.keep_last,
                    dry_run=a.dry_run, backup=not a.no_backup,
                    keep_latest_per_key=not a.no_latest_per_key,
                    compact_semantic=a.compact_semantic,
                    archive_path=(a.archive or None))
    print(json.dumps(out, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
