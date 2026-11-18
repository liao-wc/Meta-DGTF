#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""SA 运行效率微基准：规划模型快路径 / 计划缓存。

用 50ms 固定延迟的假 LLM 放大一次模型往返的成本。对比：
- old: 每次 run_core 都先调用一次规划模型（旧行为，由 DynamicOrchestrator
  在简单任务上仍 plan -> llm.chat 证明）；
- now: answer/read 快路径不调规划模型；复杂任务计划同进程缓存。
"""
from __future__ import annotations

import json
import statistics
import tempfile
import time
import sys
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from dgtf_super_agent.src.dgtf_arch import sa_core
from dgtf_super_agent.src.dgtf_arch.dynamic_orchestrator import (
    DynamicOrchestrator)

OUT = ROOT / "docs" / "reports" / "sa_runtime_efficiency.json"


class DelayLLM:
    def __init__(self, delay_ms=50.0):
        self.delay = max(0.0, delay_ms) / 1000.0
        self.calls = 0
        self.planner_calls = 0

    def chat(self, msgs, **kw):
        self.calls += 1
        text = " ".join(str((m or {}).get("content") or "")
                        for m in (msgs or []))
        if "可选 mode" in text or "运行时编排器" in text:
            self.planner_calls += 1
        time.sleep(self.delay)
        if self.planner_calls and "可选 mode" in text:
            if "实现多文件" in text:
                return {"content": '{"mode":"native","layers":["1","all"],'
                                   '"tools":[],"backends":[],"reason":"bench"}'}
            return {"content": '{"mode":"answer","layers":[],"tools":[],'
                               '"backends":[],"reason":"bench"}'}
        return {"content": "2026-11-18"}


def _run_answer_case(n=10):
    rows = []
    calls = planner = 0
    for _ in range(n):
        llm = DelayLLM(50)
        with mock.patch.object(sa_core, "_llm", return_value=llm):
            t0 = time.perf_counter()
            out = sa_core.run_core(
                {"capability_class": "answer",
                 "request": {"task": "今天日期是多少"}, "budget": {}},
                {"autonomy": "full"})
            ms = (time.perf_counter() - t0) * 1000
        rows.append(ms)
        calls += llm.calls
        planner += llm.planner_calls
        if not out.get("ok"):
            raise SystemExit("run_core failed: %s" % out.get("stop_reason"))
    return {"n": n, "p50_ms": round(statistics.median(rows), 2),
            "p95_ms": round(sorted(rows)[max(0, int(len(rows) * 0.95) - 1)], 2),
            "llm_calls_total": calls, "planner_calls_total": planner,
            "planner_calls_per_run": round(planner / n, 2)}


def _old_planner_baseline():
    """旧行为：每次简单任务额外一次规划模型往返。

    现已删除该路径，用同一段规划提示词强制走一次模型，保留可比基线。
    """
    llm = DelayLLM(50)
    t0 = time.perf_counter()
    llm.chat([{"role": "user", "content":
               "你是 Super Agent 的运行时编排器。11 层控制面固定。"
               "可选 mode：answer / native / stop。"}])
    return {"forced_model_plan_calls": llm.calls,
            "planner_calls": llm.planner_calls,
            "elapsed_ms": round((time.perf_counter() - t0) * 1000, 2)}


def _complex_plan_cache():
    llm = DelayLLM(50)
    with tempfile.TemporaryDirectory() as td:
        orch = DynamicOrchestrator(llm, td)
        task = "实现多文件重构并运行测试 " + td
        t0 = time.perf_counter()
        p1 = orch.plan(task, {}, "tools")
        first = (time.perf_counter() - t0) * 1000
        t0 = time.perf_counter()
        p2 = orch.plan(task, {}, "tools")
        second = (time.perf_counter() - t0) * 1000
    return {"model_calls": llm.calls, "planner_calls": llm.planner_calls,
            "first_ms": round(first, 2), "second_ms": round(second, 2),
            "first_mode": p1.get("mode"), "second_mode": p2.get("mode"),
            "second_source": p2.get("source")}


def main() -> int:
    now = _run_answer_case()
    old = _old_planner_baseline()
    complex_cache = _complex_plan_cache()
    saved_ms = (old.get("forced_model_plan_calls", 0)
                * 50.0)
    doc = {"schema": "meta_dgtf.sa.runtime_efficiency.v1",
           "ts": time.time(), "fake_llm_delay_ms": 50,
           "old_simple_task": old, "now_simple_task": now,
           "complex_plan_cache": complex_cache,
           "estimated_saved_ms_per_simple_task": round(saved_ms, 1),
           "note": ("旧行为每次简单任务多一次规划模型往返；"
                    "现在 answer/read 走 deterministic fast path。"
                    "复杂任务仍由模型规划，同一任务 300s 内命中计划缓存。")}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(doc, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print(json.dumps(doc, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
