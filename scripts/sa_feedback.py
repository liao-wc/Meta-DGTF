#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""CLI for SA feedback RL + memory layer."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from dgtf_engine.sa.feedback_memory import FeedbackMemory  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=str(ROOT))
    ap.add_argument("--stats", action="store_true")
    ap.add_argument("--recall", default="")
    ap.add_argument("--backends", action="store_true")
    ap.add_argument("--backfill", action="store_true")
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--rate", type=float, default=None)
    ap.add_argument("--run-id", default="")
    ap.add_argument("--note", default="")
    ap.add_argument("--task", default="")
    ap.add_argument("--compact", action="store_true")
    a = ap.parse_args()
    m = FeedbackMemory(a.root)
    if a.stats:
        print(json.dumps(m.stats(), ensure_ascii=False, indent=1))
    if a.recall:
        print(json.dumps(m.recall(a.recall, k=5), ensure_ascii=False,
                         indent=1))
    if a.backends:
        print(json.dumps(m.backend_scores(a.recall), ensure_ascii=False,
                         indent=1))
    if a.rate is not None:
        row = m.add_human_feedback(a.rate, note=a.note, run_id=a.run_id,
                                   task=a.task)
        print(json.dumps(row, ensure_ascii=False, indent=1))
    if a.backfill:
        print(json.dumps(m.backfill_episodes(only_real=True,
                                            dry_run=not a.apply),
                         ensure_ascii=False, indent=1))
    if a.compact:
        print(json.dumps(m.compact(), ensure_ascii=False, indent=1))
    if not any((a.stats, a.recall, a.rate is not None, a.compact,
               a.backends, a.backfill)):
        print(json.dumps(m.stats(), ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
