# -*- coding: utf-8 -*-
"""Append N audit rows to a shared audit file (concurrency worker)."""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from dgtf_engine.sa.arch import action_governor as ag
ag.AUDIT_FILE = Path(sys.argv[1])
n = int(sys.argv[2]) if len(sys.argv) > 2 else 20
for i in range(n):
    ag._audit({"event": "concurrency", "worker": sys.argv[3] if len(sys.argv) > 3 else "",
               "i": i})
print("done")
