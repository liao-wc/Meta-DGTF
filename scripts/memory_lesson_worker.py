# -*- coding: utf-8 -*-
"""Worker: add N lessons to a shared MemoryStore path."""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from dgtf_engine.sa.autonomy.memory import MemoryStore
path = sys.argv[1]; prefix = sys.argv[2]; n = int(sys.argv[3])
store = MemoryStore(ROOT, path=path)
for i in range(n):
    store.record({"id": "%s-%d" % (prefix, i), "title": "并发教训"},
                 {"type": "sa"}, "done", lesson="%s_LESSON_%03d" % (prefix, i))
print("done", prefix, n)
