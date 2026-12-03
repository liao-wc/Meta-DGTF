# -*- coding: utf-8 -*-
"""Queue atomic-claim benchmark: N tasks, W workers, no duplicate claims."""
from __future__ import annotations

import json
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from dgtf_engine.sa.task_queue import TaskQueue  # noqa: E402


def main() -> int:
    root = Path(tempfile.mkdtemp(prefix="queue_bench_"))
    path = root / "q.json"
    q = TaskQueue(path)
    n = 25
    for i in range(n):
        q.enqueue("并发任务 %d" % i)
    t0 = time.perf_counter()
    with ThreadPoolExecutor(max_workers=8) as ex:
        rows = list(ex.map(lambda _: TaskQueue(path).claim(
            worker_id="bench"), range(n)))
    elapsed = (time.perf_counter() - t0) * 1000
    ids = [r["id"] for r in rows if r]
    out = {"schema": "meta_dgtf.super_agent.queue_claim_bench.v1",
           "tasks": n, "workers": 8, "claimed": len(ids),
           "unique": len(set(ids)), "duplicate": len(ids) - len(set(ids)),
           "elapsed_ms": round(elapsed, 2),
           "claim_per_s": round(len(ids) / max(0.001, elapsed / 1000), 1)}
    p = ROOT / "docs" / "reports" / "queue_claim_r22.json"
    p.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=1))
    return 0 if out["duplicate"] == 0 and out["unique"] == n else 1


if __name__ == "__main__":
    raise SystemExit(main())
