# -*- coding: utf-8 -*-
"""CLI: plan/apply SA engineering-generation evolution from real gaps."""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from dgtf_engine.sa import evolution  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--apply", action="store_true")
ap.add_argument("--research", action="store_true")
a = ap.parse_args()
out = evolution.evolve(apply=a.apply, do_research=a.research)
print(json.dumps({k: out.get(k) for k in (
    "ok", "applied", "rolled_back", "generation",
    "previous_generation", "steps")}, ensure_ascii=False)[:3000])
g = out.get("gaps") or {}
if g:
    print(json.dumps({
        "desktop_count": g.get("inventory", {}).get("desktop_count"),
        "playbook_tools": g.get("inventory", {}).get("playbook_tools"),
        "preflight_errors": g.get("audit", {}).get("preflight_errors"),
        "closed_loop_failed": g.get("audit", {}).get("closed_loop_failed"),
        "failed_reasons": g.get("failures", {}).get("reasons")[:4],
        "guard_anomalies": g.get("guard_anomalies")}, ensure_ascii=False)[:2500])
raise SystemExit(0 if out.get("ok") else 1)
