# -*- coding: utf-8 -*-
"""Unified SA state snapshot across goals, memory, hybrid arms, audit, app, engine."""
from __future__ import annotations
import json, ssl, sys, time, urllib.request
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from dgtf_super_agent.src.autonomy.goal_store import GoalStore
from dgtf_super_agent.src.autonomy.memory import MemoryStore
from dgtf_engine.sa.arch import action_governor as ag

def app_health():
    try:
        t = (ROOT / "dgtf_memory" / ".access_token").read_text(encoding="utf-8").strip()
        ctx = ssl._create_unverified_context()
        with urllib.request.urlopen("https://127.0.0.1:8765/api/health?t=" + t,
                                    context=ctx, timeout=20) as r:
            h = json.loads(r.read().decode())
        return {"ok": True, "app": h.get("app"), "warnings": h.get("warnings")}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": type(exc).__name__ + ": " + str(exc)[:200]}

def main() -> int:
    goals = GoalStore(ROOT)
    mem = MemoryStore(ROOT)
    gs = goals.stats()
    ms = mem.stats()
    audit = ag.verify_audit()
    cov_path = ROOT / "docs" / "reports" / "engine_layer_coverage_20261128.json"
    try:
        cov = json.loads(cov_path.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        cov = {}
    out = {"schema": "meta_dgtf.sa_state_snapshot.v1",
           "at": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "goals": gs,
           "memory": {k: ms.get(k) for k in
                      ("total", "done", "failed", "hybrid_runs", "hybrid_rate",
                       "retry_hint_runs", "retry_hint_rate",
                       "memory_hit_runs", "memory_hit_rate")},
           "hybrid_modes": ms.get("hybrid_modes"),
           "planner_arms": ms.get("planner_arms"),
           "recent_planner_arms": ms.get("recent_planner_arms"),
           "hybrid_first_arms": ms.get("hybrid_first_arms"),
           "audit": {"ok": audit.get("ok"), "rows": audit.get("rows"),
                     "broken": audit.get("broken")},
           "engine_coverage": {"runtime_covered": cov.get("runtime_covered"),
                               "total_layers": cov.get("total_layers")},
           "app": app_health()}
    out["ok"] = bool(out["audit"]["ok"] and out["app"].get("ok"))
    path = ROOT / "docs" / "reports" / "sa_state_snapshot_20261128.json"
    path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=1)[:4000])
    return 0 if out["ok"] else 1

if __name__ == "__main__":
    raise SystemExit(main())
