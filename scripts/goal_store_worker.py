# -*- coding: utf-8 -*-
"""Worker: add N goals to a shared GoalStore path."""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from dgtf_engine.sa.autonomy.goal_store import GoalStore
path = sys.argv[1]; prefix = sys.argv[2]; n = int(sys.argv[3])
store = GoalStore(ROOT, path=path)
for i in range(n):
    store.add("%s-%03d" % (prefix, i), "并发目标 %s %d" % (prefix, i),
              priority=5)
print("done", prefix, n)
