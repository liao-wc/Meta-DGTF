# -*- coding: utf-8 -*-
"""Run concurrent audit appenders and verify the hash chain."""
from __future__ import annotations
import json, subprocess, sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from dgtf_engine.sa.arch import action_governor as ag

N_WORKERS = 6
N_EACH = 30
with tempfile.TemporaryDirectory() as td:
    path = Path(td) / "audit.jsonl"
    procs = []
    for i in range(N_WORKERS):
        procs.append(subprocess.Popen(
            [sys.executable, str(ROOT / "scripts" / "audit_worker.py"),
             str(path), str(N_EACH), str(i)],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            text=True, encoding="utf-8", errors="replace",
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)))
    outs = [p.communicate(timeout=120) for p in procs]
    bad = [o for o in outs if o[1].strip()]
    ag.AUDIT_FILE = path
    try:
        v = ag.verify_audit()
    finally:
        ag.AUDIT_FILE = ROOT / "dgtf_memory" / "action_audit" / "audit.jsonl"
    rows = len(path.read_text(encoding="utf-8").splitlines()) if path.is_file() else 0
    out = {"ok": bool(v.get("ok")) and rows == N_WORKERS * N_EACH,
           "rows": rows, "expected": N_WORKERS * N_EACH,
           "verify": v, "stderr": [x[1][:200] for x in bad[:2]]}
    print(json.dumps(out, ensure_ascii=False, indent=1))
    raise SystemExit(0 if out["ok"] else 1)
