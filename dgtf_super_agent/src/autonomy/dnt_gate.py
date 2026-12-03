# -*- coding: utf-8 -*-
"""DNT gate for autonomy: commit / pending / undecided on real evidence.

Only hard-fails when verification passes but there is no substantive
machine-checkable evidence; DNT trace is attached in all cases.
"""
from __future__ import annotations

from dgtf_engine.sa.arch import dnt_phase
from dgtf_engine.sa.arch.dnt_calibration import calibrate
from dgtf_engine.sa.arch.dnt_number_evidence import check as number_check
from dgtf_engine.sa.arch.dnt_layer_attribution import attribute as layer_attribute
from dgtf_engine.sa.arch.sa_layer_runtime import evaluate as layer_runtime


_SUBSTANTIVE = {
    "shell", "file_write", "file_patch", "write_run", "file_read",
    "search", "web_search", "http", "browser", "tests",
    "mcp", "mcp_call",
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
        if t not in _SUBSTANTIVE and not t.startswith("browser_"):
            continue
        if t in ("mcp", "mcp_call") and e.get("ok") is False:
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
    cal = calibrate(plan)
    state = str(cal.get("effective_state") or plan.get("state") or "undecided")
    substantive = _substantive(rows)
    # 没有机器可核验证据（shell/file/tests/output）就不允许完成；
    # Commit Head 不再被信任，语义支撑不能单独替代证据。
    has_output = any(str(e).startswith("output:")
                     for e in ((verified or {}).get("evidence") or []))
    _approval = False
    try:
        _ans = str((result or {}).get("answer") or "")
        _nested = ((result or {}).get("result") or {})
        _stops = [str((result or {}).get("stop_reason") or ""),
                  str(_nested.get("stop_reason") or "")]
        _approval = ("approval_required" in _stops
                     or "批准 act-" in _ans
                     or "确认请回复" in _ans)
    except Exception:  # noqa: BLE001
        _approval = False
    ok = bool((substantive or has_output) and not _approval)
    reason = "DNT：动作待人工审批，不算完成" if _approval else ""
    # 合成测试 runner 没有真实工具产物；测试目标只保留 trace，不套生产硬门。
    _is_test = str((goal or {}).get("source") or "") == "test"
    if _is_test:
        ok = True
    elif not ok:
        reason = "DNT：缺机器可核验证据（shell/file/tests/output），不允许完成"
    try:
        _num = number_check(str((result or {}).get("answer") or ""), texts)
    except Exception:  # noqa: BLE001
        _num = {}
    try:
        _layer = layer_attribute(result)
    except Exception:  # noqa: BLE001
        _layer = {}
    if not ok and _layer.get("failed_layers"):
        reason = (reason + "；" + str(_layer.get("summary") or ""))[:1200]
    try:
        _rt_dnt = dict(plan or {})
        _rt_dnt["calibration"] = cal
        _rt_dnt["trace"] = plan.get("trace") or {"plan": plan}
        _rt_dnt["layer_attribution"] = _layer
        _runtime = layer_runtime(result, verified, _rt_dnt)
    except Exception as exc:  # noqa: BLE001
        # fail-closed：运行时覆盖计算失败不能被当作“全部覆盖”。
        _runtime = {"schema": "sa_layer_runtime_coverage_v1",
                    "observed": {}, "missing": [], "required": [],
                    "critical_missing": [{"layer": "runtime",
                                          "reason": "layer_runtime_error"}],
                    "coverage_ratio": 0.0, "ok": False,
                    "error": "%s: %s" % (type(exc).__name__, str(exc)[:200])}
    _critical = _runtime.get("critical_missing") or []
    if ok and _critical and not _is_test:
        ok = False
        _cl = ",".join(str(x.get("layer")) for x in _critical)
        reason = (reason + "；运行时关键层缺失：" + _cl)[:1200]
    return {"ok": ok, "state": state, "raw_state": cal.get("raw_state"),
            "support": plan.get("support"), "phase": plan.get("phase"),
            "reason": reason, "substantive": substantive,
            "has_output": has_output, "calibration": cal,
            "number_evidence": _num,
            "layer_attribution": _layer,
            "layer_runtime": _runtime,
            "trace": dnt_phase.trace(plan),
            "prompt": str(plan.get("prompt") or "")[:1200]}
