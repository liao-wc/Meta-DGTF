# -*- coding: utf-8 -*-
"""Measure native engine result-cache hit latency (no paid API)."""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from dgtf_super_agent.src.dgtf_arch import engine as arch_engine  # noqa: E402
from dgtf_engine.sa.cache import clear as clear_cache  # noqa: E402
from dgtf_super_agent.src.dgtf_native.executor import ReferenceExecutor  # noqa: E402


class Slow(ReferenceExecutor):
    def execute(self, entry, context):
        time.sleep(0.1)
        return super().execute(entry, context)


def main() -> int:
    clear_cache()
    plan = {"engine": "dgtf_native",
            "request": {"task": "缓存基准：请分析该方案的优势与风险，并给出最终决策"},
            "route": ["0", "1", "both", "all"],
            "dispatch_plan": {}, "budget": {}}
    ctx = {"route": ["0", "1", "both", "all"],
           "native_executor": Slow(), "run_id": "cache-bench"}
    t0 = time.perf_counter()
    first = arch_engine.run_engine(plan, None, ctx, emit=None)
    t1 = time.perf_counter()
    second = arch_engine.run_engine(plan, None, ctx, emit=None)
    t2 = time.perf_counter()
    out = {"schema": "meta_dgtf.native.cache_bench.v1",
           "first_ms": round((t1 - t0) * 1000, 2),
           "second_ms": round((t2 - t1) * 1000, 2),
           "first_cached": bool(first["meta"]["native"].get("cached")),
           "second_cached": bool(second["meta"]["native"].get("cached")),
           "same_answer": first.get("answer") == second.get("answer"),
           "cache": (second["meta"]["native"].get("cache") or {})}
    p = ROOT / "docs" / "reports" / "native_cache_bench_r14.json"
    p.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
