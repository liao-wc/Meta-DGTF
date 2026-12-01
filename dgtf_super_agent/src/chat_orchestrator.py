# -*- coding: utf-8 -*-
"""SA direct chat orchestration: remote-first with local fallback in parallel.

Pure chat questions (no tools/write intent) should not depend on a single
backend. We race a remote worker and a local worker, prefer a valid remote
answer, and fall back to local when remote is unavailable/slow. Tool tasks are
left to the DSH agent (which can actually execute tools).
"""
from __future__ import annotations
import concurrent.futures as cf
import time

from . import backend_dispatch as bd
from .backend_impls import build_registry


def _valid(res) -> bool:
    return bool((res or {}).get("ok")) and bool(str((res or {}).get("answer") or "").strip())


def run_direct_chat(text: str, history=None, timeout: float = 25.0) -> dict:
    t = str(text or "").strip()
    if not t:
        return {"ok": False, "error": "text_required"}
    if bd.needs_tools(t) or bd.write_intent(t):
        return {"ok": False, "reason": "tool_task", "backend": ""}
    timeout = max(5.0, min(60.0, float(timeout or 25.0)))
    reg = build_registry({})
    ctx = {"budget_mode": "balanced", "skip_balance_probe": True,
           "backend_timeout_s": min(20.0, timeout), "allow_relay": True,
           "history": list(history or [])[-8:]}
    p = bd.plan(t, ctx, reg)
    chain = list(p.get("chain") or [])
    local_names = [n for n in chain
                   if n in ("local_hybrid", "mission", "local")]
    local_chain = local_names[:1]
    remote_plan = {"chain": ["remote"] if "remote" in chain else [],
                   "reasons": ["chat direct: remote first"],
                   "unavailable": p.get("unavailable") or [],
                   "chosen": "remote" if "remote" in chain else ""}
    local_plan = {"chain": local_chain,
                  "reasons": ["chat direct: local fallback"],
                  "unavailable": [], "chosen": local_chain[0] if local_chain else ""}
    workers = []

    def _remote():
        t0 = time.time()
        r = bd.dispatch(t, ctx, reg, planned=remote_plan)
        r["ms"] = int((time.time() - t0) * 1000)
        return r

    def _local():
        t0 = time.time()
        r = bd.dispatch(t, ctx, reg, planned=local_plan)
        r["ms"] = int((time.time() - t0) * 1000)
        return r

    # 注意：不要用 with ThreadPoolExecutor，否则 remote 成功后上下文退出
    # 会等待仍在跑的本地 worker（实测多等 ~10s）。remote 成功立即返回，
    # 本地 worker 后台继续作为备用；只有 remote 失败才等本地结果。
    ex = cf.ThreadPoolExecutor(max_workers=2)
    fr = ex.submit(_remote)
    fl = ex.submit(_local) if local_chain else None
    try:
        rr = fr.result(timeout=timeout)
    except Exception as exc:  # noqa: BLE001
        rr = {"ok": False, "backend": "remote",
              "error": "%s: %s" % (type(exc).__name__, str(exc)[:160])}
    workers.append({"worker": "remote", "ok": bool(rr.get("ok")),
                    "backend": rr.get("backend"), "ms": rr.get("ms")})
    if _valid(rr):
        ex.shutdown(wait=False, cancel_futures=True)
        return {"ok": True, "answer": str(rr.get("answer") or ""),
                "backend": "remote", "workers": workers,
                "attempts": rr.get("attempts") or [],
                "plan_chain": chain, "elapsed_ms": rr.get("ms")}
    lr = {"ok": False, "backend": ""}
    if fl is not None:
        try:
            lr = fl.result(timeout=max(1.0, timeout - 2.0))
        except Exception as exc:  # noqa: BLE001
            lr = {"ok": False, "error": "%s: %s" % (
                type(exc).__name__, str(exc)[:160])}
    ex.shutdown(wait=False, cancel_futures=True)
    workers.append({"worker": "local", "ok": bool(lr.get("ok")),
                    "backend": lr.get("backend"), "ms": lr.get("ms")})
    if _valid(lr):
        return {"ok": True, "answer": str(lr.get("answer") or ""),
                "backend": lr.get("backend") or "local",
                "workers": workers, "attempts": lr.get("attempts") or [],
                "plan_chain": chain, "elapsed_ms": lr.get("ms")}
    return {"ok": False, "error": "all_chat_workers_failed",
            "workers": workers, "plan_chain": chain}
