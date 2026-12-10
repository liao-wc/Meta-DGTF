# -*- coding: utf-8 -*-
"""Cross-process goal-store concurrency stress: 4 workers x 25 adds."""
from __future__ import annotations
import json, subprocess, sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from dgtf_engine.sa.autonomy.goal_store import GoalStore

WORKERS = 4
EACH = 25
with tempfile.TemporaryDirectory() as td:
    path = str(Path(td) / "goals.json")
    GoalStore(ROOT, path=path)  # create file
    procs = []
    for i in range(WORKERS):
        procs.append(subprocess.Popen(
            [sys.executable, str(ROOT / "scripts" / "goal_store_worker.py"),
             path, "W%d" % i, str(EACH)],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
            encoding="utf-8", errors="replace",
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)))
    outs = [p.communicate(timeout=180) for p in procs]
    store = GoalStore(ROOT, path=path)
    rows = store._load().get("goals") or []
    titles = {str(g.get("title")) for g in rows}
    expected = {"W%d-%03d" % (i, j) for i in range(WORKERS)
                for j in range(EACH)}
    out = {"ok": len(rows) == WORKERS * EACH and titles == expected,
           "rows": len(rows), "expected": WORKERS * EACH,
           "missing": sorted(expected - titles)[:10],
           "extra": sorted(titles - expected)[:10],
           "stderr": [x[1][:200] for x in outs if x[1].strip()][:2]}
    (ROOT / "docs" / "reports" / "goalstore_concurrency_20261129.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=1))
    raise SystemExit(0 if out["ok"] else 1)
