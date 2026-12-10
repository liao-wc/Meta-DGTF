# -*- coding: utf-8 -*-
"""Concurrent lesson-index stress: 4 workers x 10 lessons."""
from __future__ import annotations
import json, subprocess, sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from dgtf_engine.sa.autonomy.memory import MemoryStore

WORKERS = 4
EACH = 10
with tempfile.TemporaryDirectory() as td:
    path = str(Path(td) / "memory.jsonl")
    MemoryStore(ROOT, path=path)
    procs = []
    for i in range(WORKERS):
        procs.append(subprocess.Popen(
            [sys.executable, str(ROOT / "scripts" / "memory_lesson_worker.py"),
             path, "W%d" % i, str(EACH)],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
            encoding="utf-8", errors="replace",
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)))
    outs = [p.communicate(timeout=120) for p in procs]
    store = MemoryStore(ROOT, path=path)
    raw_lines = [ln for ln in Path(path).read_text(
        encoding="utf-8", errors="replace").splitlines() if ln.strip()]
    valid = 0
    for ln in raw_lines:
        try:
            json.loads(ln); valid += 1
        except Exception:
            pass
    lessons = store.lessons(500)
    expected = {"W%d_LESSON_%03d" % (i, j) for i in range(WORKERS)
                for j in range(EACH)}
    out = {"ok": (len(lessons) == WORKERS * EACH
                   and expected.issubset(set(lessons))
                   and len(raw_lines) == WORKERS * EACH
                   and valid == WORKERS * EACH),
           "lessons": len(lessons), "expected": WORKERS * EACH,
           "memory_lines": len(raw_lines), "memory_valid": valid,
           "missing": sorted(expected - set(lessons))[:10],
           "stderr": [x[1][:200] for x in outs if x[1].strip()][:2]}
    (ROOT / "docs" / "reports" / "memory_lesson_concurrency_20261129.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=1))
    raise SystemExit(0 if out["ok"] else 1)
