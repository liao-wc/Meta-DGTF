# -*- coding: utf-8 -*-
"""Compact autonomy goals.json: keep pending/active full, archive done/failed.

Usage: python scripts/compact_goals.py --apply
"""
from __future__ import annotations
import argparse, json, shutil, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--keep-recent", type=int, default=300)
    a = ap.parse_args()
    gp = ROOT / "dgtf_memory" / "autonomy" / "goals.json"
    before = gp.stat().st_size
    d = json.loads(gp.read_text(encoding="utf-8"))
    goals = d.get("goals") or []
    if not a.apply:
        print(json.dumps({"dry_run": True, "goals": len(goals),
                          "size": before}, ensure_ascii=False))
        return 0
    bak = gp.with_name("goals.json.bak_compact_" +
                       time.strftime("%Y%m%d_%H%M%S"))
    shutil.copy2(gp, bak)
    from dgtf_engine.sa.autonomy.goal_store import GoalStore
    st = GoalStore(ROOT)
    with st._xlock():
        d = st._load()
        out = []
        for g in d.get("goals") or []:
            g = dict(g)
            if str(g.get("status")) in ("done", "failed", "blocked"):
                r = g.get("result") or {}
                g["result"] = {"answer": str(r.get("answer") or "")[:200],
                               "stop_reason": str(r.get("stop_reason") or "")[:80],
                               "archived": True}
                g.pop("review", None)
                g.pop("evidence", None)
                if not isinstance(g.get("attempts"), int):
                    g["attempts"] = int(g.get("attempts") or 0)
                if g.get("last_error"):
                    g["last_error"] = str(g["last_error"])[:160]
            out.append(g)
        d["goals"] = out
        st._data = d
        st._save()
    for p in gp.parent.glob("goals.json.tmp-*"):
        try:
            p.unlink()
        except Exception:  # noqa: BLE001
            pass
    print(json.dumps({"goals": len(out), "before": before,
                      "after": gp.stat().st_size, "backup": bak.name},
                     ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
