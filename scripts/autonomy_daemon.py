#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""CLI for the Super Agent autonomy loop."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from dgtf_super_agent.src.autonomy.goal_store import GoalStore, seed_phases
from dgtf_super_agent.src.autonomy.loop import AutonomyLoop


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=str(ROOT))
    ap.add_argument("--status", action="store_true")
    ap.add_argument("--goals", action="store_true")
    ap.add_argument("--seed", action="store_true")
    ap.add_argument("--run", action="store_true")
    ap.add_argument("--steps", type=int, default=1)
    ap.add_argument("--interval", type=float, default=0.0)
    ap.add_argument("--tests", default="")
    ap.add_argument("--allow-rollback", action="store_true")
    ap.add_argument("--stop", action="store_true")
    ap.add_argument("--pause", action="store_true")
    ap.add_argument("--resume", action="store_true")
    ap.add_argument("--add", default="")
    ap.add_argument("--priority", type=int, default=5)
    a = ap.parse_args()
    base = Path(a.root).resolve()
    auto = base / "dgtf_memory" / "autonomy"
    auto.mkdir(parents=True, exist_ok=True)
    if a.stop:
        (auto / "STOP").write_text("stop", encoding="utf-8")
        print("STOP requested")
        return 0
    if a.pause:
        (auto / "PAUSE").write_text("pause", encoding="utf-8")
        print("PAUSED")
        return 0
    if a.resume:
        for name in ("STOP", "PAUSE"):
            try:
                (auto / name).unlink()
            except Exception:
                pass
        print("RESUMED")
        return 0
    store = GoalStore(base)
    if a.seed:
        rows = seed_phases(store)
        print(json.dumps({"seeded": [x["title"] for x in rows],
                          "stats": store.stats()}, ensure_ascii=True, indent=1))
    if a.add:
        g = store.add(a.add, a.add, priority=a.priority, source="cli")
        print(json.dumps(g, ensure_ascii=True, indent=1))
    if a.goals or a.status:
        print(json.dumps({"stats": store.stats(),
                          "goals": store.goals()}, ensure_ascii=True, indent=1))
    if a.run:
        loop = AutonomyLoop(base, interval=a.interval, tests=a.tests,
                            allow_rollback=a.allow_rollback)
        reports = loop.run(steps=max(1, a.steps), interval=a.interval)
        print(json.dumps(reports, ensure_ascii=True, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
