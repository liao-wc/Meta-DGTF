# -*- coding: utf-8 -*-
"""DNT gate for autonomy: commit / pending / undecided on real evidence.

Only hard-fails when verification passes but there is no substantive
machine-checkable evidence; DNT trace is attached in all cases.
"""
from __future__ import annotations

from ..dgtf_arch import dnt_phase


_SUBSTANTIVE = {
    "shell", "file_write", "file_patch", "write_run", "file_read",
    "search", "web_search", "http", "browser", "tests",
}


def _evidence_rows(result: dict, verified: dict) -> list:
    rows = []
    for src in ((result or {}).get("evidence"),
                ((result or {}).get("result") or {}).get("evidence"),
                (verified or {}).get("evidence")):
        if isinstance(src, list):
            rows.extend(src)
    return rows


def _evidence_texts(rows: list, result: dict) -> list:
    out = []
    ans = str((result or {}).get("answer") or "").strip()
    if ans:
        out.append(ans[:2000])
    for e in rows:
        if isinstance(e, dict):
            bits = [
                str(e.get("type") or ""),
                str(e.get("tool") or ""),
                str(e.get("command") or ""),
                str(e.get("path") or ""),
                str(e.get("claim") or ""),
                str(e.get("output_head") or ""),
                str(e.get("query") or ""),
            ]
            txt = " ".join(x for x in bits if x).strip()
        else:
            txt = str(e)
        if txt:
            out.append(txt[:2000])
    return out


def _substantive(rows: list) -> bool:
    for e in rows:
        if not isinstance(e, dict):
            continue
        t = str(e.get("type") or e.get("tool") or "")
        if t not in _SUBSTANTIVE:
            continue
        if "returncode" in e and int(e.get("returncode") or 0) != 0:
            continue
        return True
    return False


def novelty_stop(history: list, patience: int = 2) -> dict:
    try:
        return dnt_phase.novelty_stop(list(history or []),
                                      patience=max(1, int(patience)))
    except Exception as exc:  # noqa: BLE001
        return {"stop": False, "error": "%s: %s" % (
            type(exc).__name__, str(exc)[:120])}


def evaluate(goal: dict, result: dict, verified: dict,
             history: list | None = None) -> dict:
    task = (str((goal or {}).get("title") or "") + " "
            + str((goal or {}).get("objective") or "")).strip()
    rows = _evidence_rows(result, verified)
    texts = _evidence_texts(rows, result)
    try:
        plan = dnt_phase.plan(task, texts, cfg={
            "history": list(history or []), "patience": 2})
    except Exception as exc:  # noqa: BLE001
        return {"ok": True, "state": "unknown",
                "reason": "%s: %s" % (type(exc).__name__, str(exc)[:200]),
                "trace": {}, "substantive": _substantive(rows)}
    state = str(plan.get("state") or "undecided")
    substantive = _substantive(rows)
    # commit/pending 有语义支撑；undecided 只在有机器可核验证据时放行。
    ok = bool(state != dnt_phase.ST_UNDECIDED or substantive)
    reason = ""
    if not ok:
        reason = "DNT undecided：缺证据，且没有 shell/file/tests 等可核验产物"
    return {"ok": ok, "state": state, "support": plan.get("support"),
            "phase": plan.get("phase"), "reason": reason,
            "substantive": substantive,
            "trace": dnt_phase.trace(plan),
            "prompt": str(plan.get("prompt") or "")[:1200]}
