# -*- coding: utf-8 -*-
"""DSH workflow 语义的 SA 适配：pipeline / parallel / phase。

DSH workflow 的核心不是任意 JS：
- 每个 item 独立跑自己的阶段序列，阶段之间没有全局 barrier；
- `parallel` 只做并发等待，失败不伪装成部分成功；
- phase/log 是过程事件，不进入最终答案；
- 结果必须有界，避免把大输出塞回模型上下文。

本模块只做纯编排，具体子任务执行由调用方注入 run_stage。
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed


class WorkflowError(RuntimeError):
    pass


def _clip(x, n=4000) -> str:
    s = str(x if x is not None else "")
    return s if len(s) <= n else s[:n] + "…<truncated>"


def run_pipeline(items, stages, run_stage, max_workers=4,
                 timeout_s=120, phase=None, log=None,
                 cancel_event=None, permission="workspace-write") -> list:
    """items × stages 的独立 pipeline；返回每 item 一行。"""
    its = list(items or [])
    sts = list(stages or [])
    if not its:
        return []
    if not sts:
        raise WorkflowError("stages required")
    if str(permission or "") == "read-only" and any(
            bool((st or {}).get("writes")) for st in sts):
        raise WorkflowError("read_only_workflow")
    workers = max(1, min(8, int(max_workers or 4)))
    timeout = max(1.0, float(timeout_s or 120))

    def _notify(kind, text):
        cb = phase if kind == "phase" else log
        if cb is not None:
            try:
                cb(text)
            except Exception:
                pass

    def _one(item):
        row = {"item": _clip(item, 2000), "stages": [], "ok": True,
               "output": "", "error": ""}
        prev = None
        for idx, st in enumerate(sts):
            if cancel_event is not None and cancel_event.is_set():
                row["ok"] = False
                row["error"] = "cancelled"
                row["stages"].append({"name": str((st or {}).get("name") or "stage"),
                                      "ok": False, "output": "cancelled"})
                return row
            name = str((st or {}).get("name") or ("stage-%d" % (idx + 1)))
            _notify("phase", name)
            try:
                out = run_stage(item, st, prev, idx)
            except Exception as exc:  # noqa: BLE001
                row["ok"] = False
                row["error"] = "%s: %s" % (type(exc).__name__, str(exc)[:300])
                row["stages"].append({"name": name, "ok": False,
                                      "output": row["error"]})
                return row
            text = _clip(out, 4000)
            row["stages"].append({"name": name, "ok": True, "output": text})
            prev = out
            row["output"] = text
            _notify("log", "%s: %s" % (name, text[:300]))
        return row

    rows = [None] * len(its)
    ex = ThreadPoolExecutor(max_workers=min(workers, len(its)))
    futs = {ex.submit(_one, item): i for i, item in enumerate(its)}
    try:
        for fut in as_completed(futs, timeout=timeout):
            i = futs[fut]
            try:
                rows[i] = fut.result()
            except Exception as exc:  # noqa: BLE001
                rows[i] = {"item": _clip(its[i], 2000), "stages": [], "ok": False,
                           "output": "", "error": "%s: %s" % (
                               type(exc).__name__, str(exc)[:300])}
    except Exception:  # TimeoutError / futures errors
        pass
    finally:
        ex.shutdown(wait=False)
    for i, row in enumerate(rows):
        if row is None:
            rows[i] = {"item": _clip(its[i], 2000), "stages": [], "ok": False,
                       "output": "", "error": "workflow_timeout"}
    return rows


def parallel(thunks, max_workers=4, timeout_s=120) -> list:
    """并发执行零参函数；异常项返回 None，不伪造成功。"""
    fns = list(thunks or [])
    if not fns:
        return []
    workers = max(1, min(8, int(max_workers or 4)))
    timeout = max(1.0, float(timeout_s or 120))
    rows = [None] * len(fns)
    ex = ThreadPoolExecutor(max_workers=min(workers, len(fns)))
    futs = {ex.submit(fn): i for i, fn in enumerate(fns)}
    try:
        for fut in as_completed(futs, timeout=timeout):
            i = futs[fut]
            try:
                rows[i] = fut.result()
            except Exception:
                rows[i] = None
    except Exception:
        pass
    finally:
        ex.shutdown(wait=False)
    return rows
