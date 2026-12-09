# -*- coding: utf-8 -*-
"""只读工具并发执行器（阶段五折中：单模型 + 并行工具，非并行模型实例）。

为什么需要它
------------
此前 autonomous.py 主循环内联了一段 ThreadPoolExecutor 并发跑
list_files/read_file/search_text，但：
- 白名单硬编码在函数体里，子 Agent 循环仍是串行；
- 没有任何判据覆盖这条分支，「能不能真并发」无人验证。

本模块把并行调度提取成共享实现，特性：
- **只读白名单**：只有明确只读的工具才允许并发（写/删/委托一律串行）；
- **保序**：结果按调用 id 回填，与工具完成顺序无关；
- **异常隔离**：单个工具抛异常不影响其他工具，转成结构化错误结果；
- **可注入**：executor 由调用方传入 (name, args) -> result，便于零外部依赖单测。

并发的是工具 I/O，不是模型实例：6GB 显存只够一个 35B，这条路不碰显存。
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor

# 只读工具白名单：这些工具无副作用，可安全并发。
# 写文件、删除、委托、外部调用一律不在此列。
SAFE_PARALLEL_TOOLS = frozenset({
    "list_files", "read_file", "search_text",
})


def partition_calls(parsed, safe_tools=None):
    """把 [(call_id, name, args)] 分成 (可并发, 需串行)，保持各自原顺序。"""
    safe = set(safe_tools if safe_tools is not None else SAFE_PARALLEL_TOOLS)
    parallel, serial = [], []
    for item in (parsed or []):
        try:
            name = str(item[1] or "")
        except (IndexError, TypeError):
            serial.append(item)
            continue
        (parallel if name in safe else serial).append(item)
    return parallel, serial


def run_parallel(parallel, executor, max_workers=4):
    """并发执行只读工具，返回 {call_id: result}。

    - 结果按 call_id 回填，与完成顺序无关（保序语义）；
    - 单工具异常转结构化错误，不扩散；
    - parallel 为空或只有一条时不建线程池（避免无谓开销）。
    """
    calls = list(parallel or [])
    out = {}
    if not calls:
        return out
    if len(calls) == 1:
        cid, name, args = calls[0]
        try:
            out[cid] = executor(name, args)
        except Exception as exc:  # noqa: BLE001
            out[cid] = _error_result(exc)
        return out

    workers = max(2, min(int(max_workers or 4), len(calls)))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {}
        for cid, name, args in calls:
            futures[pool.submit(executor, name, args)] = cid
        for fut in futures:
            cid = futures[fut]
            try:
                out[cid] = fut.result()
            except Exception as exc:  # noqa: BLE001
                out[cid] = _error_result(exc)
    return out


def _error_result(exc) -> dict:
    return {"ok": False,
            "error": "%s: %s" % (type(exc).__name__, str(exc)[:300]),
            "output": "工具并发执行失败（已隔离，不影响其他调用）"}


def merge_results(parsed, parallel_results, serial_fn):
    """按原调用顺序产出 [(call_id, result)]：并发结果查表，串行就地执行。"""
    merged = []
    pres = dict(parallel_results or {})
    for item in (parsed or []):
        cid, name, args = item[0], item[1], item[2]
        if cid in pres:
            merged.append((cid, pres[cid]))
        else:
            try:
                merged.append((cid, serial_fn(name, args)))
            except Exception as exc:  # noqa: BLE001
                merged.append((cid, _error_result(exc)))
    return merged


def stats(parallel, results) -> dict:
    """并发审计数据，供 emit 使用（不泄露结果正文）。"""
    ok = sum(1 for r in (results or {}).values()
             if isinstance(r, dict) and r.get("ok") is True)
    return {"parallel_calls": len(parallel or []),
            "completed": len(results or {}), "ok": ok,
            "failed": len(results or {}) - ok}
