# -*- coding: utf-8 -*-
"""CLI: plan/apply SA engineering-generation evolution."""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from dgtf_super_agent.src import evolution  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--apply", action="store_true")
a = ap.parse_args()
out = evolution.evolve(apply=a.apply)
print(json.dumps({k: out.get(k) for k in (
    "ok", "applied", "rolled_back", "generation",
    "previous_generation")}, ensure_ascii=False))
if out.get("inventory"):
    print(json.dumps({k: out["inventory"].get(k) for k in (
        "desktop_count", "playbook_tools", "missing_playbook",
        "capability_groups")}, ensure_ascii=False)[:1000])
raise SystemExit(0 if out.get("ok") else 1)
