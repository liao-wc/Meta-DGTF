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


_BAD_MARKERS = ("dsh 执行失败", "traceback", "无法回答", "抱歉，我不能",
                "作为ai", "模型不可用", "all_chat_workers_failed",
                "error:", "timeout", "超时未", "no_backend")


def answer_quality(question: str, answer: str) -> tuple:
    """Return (ok, reason). Reject empty/error/echo/repetitive answers."""
    q = str(question or "").strip()
    a = str(answer or "").strip()
    if not a:
        return False, "empty"
    if len(a) < 2:
        return False, "too_short"
    low = a.lower()
    for m in _BAD_MARKERS:
        if m in low:
            return False, "error_marker:" + m
    qn = "".join(q.split()).lower()
    an = "".join(a.split()).lower()
    if qn and (an == qn or (len(an) <= len(qn) + 2 and qn in an)):
        return False, "question_echo"
    if len(a) >= 24:
        uniq = len(set(a))
        if uniq / float(len(a)) < 0.12:
            return False, "repetitive"
    return True, "ok"


def _valid(res, question: str = "") -> bool:
    return (bool((res or {}).get("ok"))
            and answer_quality(question, (res or {}).get("answer") or "")[0])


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
    _rq, _rwhy = answer_quality(t, rr.get("answer") or "")
    workers.append({"worker": "remote", "ok": bool(rr.get("ok")),
                    "backend": rr.get("backend"), "ms": rr.get("ms"),
                    "quality": _rwhy})
    if _rq:
        ex.shutdown(wait=False, cancel_futures=True)
        return {"ok": True, "answer": str(rr.get("answer") or ""),
                "backend": "remote", "workers": workers,
                "attempts": rr.get("attempts") or [],
                "plan_chain": chain, "elapsed_ms": rr.get("ms"),
                "quality": _rwhy}
    # remote 有响应但质量不合格：立即重试一次（空答/跑题/错误串通常可恢复）。
    if rr.get("ok"):
        try:
            rr2 = _remote()
        except Exception:  # noqa: BLE001
            rr2 = {"ok": False, "backend": "remote"}
        _r2q, _r2why = answer_quality(t, rr2.get("answer") or "")
        workers.append({"worker": "remote_retry", "ok": bool(rr2.get("ok")),
                        "backend": rr2.get("backend"), "ms": rr2.get("ms"),
                        "quality": _r2why})
        if _r2q:
            ex.shutdown(wait=False, cancel_futures=True)
            return {"ok": True, "answer": str(rr2.get("answer") or ""),
                    "backend": "remote", "workers": workers,
                    "attempts": rr2.get("attempts") or [],
                    "plan_chain": chain, "elapsed_ms": rr2.get("ms"),
                    "quality": _r2why}
        rr = rr2
    lr = {"ok": False, "backend": ""}
    if fl is not None:
        try:
            lr = fl.result(timeout=max(1.0, timeout - 2.0))
        except Exception as exc:  # noqa: BLE001
            lr = {"ok": False, "error": "%s: %s" % (
                type(exc).__name__, str(exc)[:160])}
    ex.shutdown(wait=False, cancel_futures=True)
    _lq, _lwhy = answer_quality(t, lr.get("answer") or "")
    workers.append({"worker": "local", "ok": bool(lr.get("ok")),
                    "backend": lr.get("backend"), "ms": lr.get("ms"),
                    "quality": _lwhy})
    if _lq:
        return {"ok": True, "answer": str(lr.get("answer") or ""),
                "backend": lr.get("backend") or "local",
                "workers": workers, "attempts": lr.get("attempts") or [],
                "plan_chain": chain, "elapsed_ms": lr.get("ms"),
                "quality": _lwhy}
    return {"ok": False, "error": "all_chat_workers_failed",
            "quality_reasons": {"remote": _rwhy, "local": _lwhy},
            "workers": workers, "plan_chain": chain}
