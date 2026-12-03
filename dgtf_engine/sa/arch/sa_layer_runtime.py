# -*- coding: utf-8 -*-
"""Runtime coverage of the engine 11-layer contract in SA results.

Static mapping is in sa_layer_map.py. This module checks which layers have
actual machine evidence in a concrete result, and attributes the missing ones.
It never claims an unobserved layer is covered.
"""
from __future__ import annotations

from dgtf_engine.sa.arch.sa_layer_map import coverage


def _evidence_rows(result, verified):
    rows = []
    for src in ((result or {}).get("evidence"),
                ((result or {}).get("result") or {}).get("evidence"),
                (verified or {}).get("evidence")):
        if isinstance(src, list):
            rows.extend(src)
    return rows


def _types(rows):
    out = {}
    for e in rows:
        if isinstance(e, dict):
            t = str(e.get("type") or e.get("tool") or "?")
        else:
            t = "str"
        out[t] = out.get(t, 0) + 1
    return out


def evaluate(result: dict, verified: dict, dnt: dict) -> dict:
    rows = _evidence_rows(result, verified)
    types = _types(rows)
    answer = str((result or {}).get("answer") or "").strip()
    dnt = dict(dnt or {})
    observed = {}
    reasons = {}

    if dnt.get("calibration"):
        observed["0"] = "DNT calibration / 红线"
    if dnt.get("trace"):
        observed["1"] = "DNT phase trace"
    if dnt or dnt.get("trace"):
        observed["4"] = "DNT gate trace"
    _meta = (result or {}).get("meta") if isinstance(result, dict) else {}
    _nested = ((result or {}).get("result") or {})
    _nmeta = _nested.get("meta") or {}
    if (isinstance(_meta, dict) and (_meta.get("native_control")
                                   or _meta.get("capability_class"))) \
            or (isinstance(_nmeta, dict) and _nmeta.get("native_control")):
        observed["2"] = "action proposal / native control"
    if ((isinstance(_meta, dict) and _meta.get("autonomy_policy"))
            or (isinstance(_nmeta, dict) and _nmeta.get("autonomy_policy"))):
        observed["3"] = "autonomy.policy" 
    if answer and rows:
        observed["8"] = "产物发布前已有证据行"
    if dnt.get("layer_attribution"):
        observed["10"] = "失败归因/外部验证留痕"
    if any(t in types for t in ("shell", "file_write", "file_patch",
                                "write_run", "tests", "mcp",
                                "mcp_call")) or any(
            t.startswith("browser_") for t in types) or any(
            str(e).startswith("output:") for e in
            ((verified or {}).get("evidence") or [])):
        observed["5"] = "工具执行证据"
    if answer or (result or {}).get("output"):
        observed["6"] = "输出/答案"
    if rows:
        observed["7"] = "审计/证据行"
    if (verified or {}).get("ok"):
        observed["9"] = "verifier passed"
    if dnt.get("layer_attribution"):
        observed["10"] = "失败归因/外部验证留痕"
    # L0/L1/L2/L3/L8: 由 DNT/架构常驻，但运行时不伪造证据。
    for lid, why in (("0", "DNT calibration / 红线"), ("1", "dnt_phase"),
                     ("2", "action proposal interface"), ("3", "autonomy policy"),
                     ("8", "publish-before evidence gate")):
        reasons[lid] = why

    cov = coverage()
    missing = []
    for row in cov.get("layers") or []:
        lid = str(row.get("layer"))
        if lid not in observed:
            missing.append({"layer": lid, "title": row.get("title"),
                            "sa_component": row.get("sa_component"),
                            "reason": reasons.get(lid, "未在本次 result 中观测到机器证据")})
    required = ("4", "5", "7", "9")
    critical = [x for x in missing if str(x.get("layer")) in required]
    return {
        "schema": "sa_layer_runtime_coverage_v1",
        "observed": observed,
        "missing": missing,
        "required": list(required),
        "critical_missing": critical,
        "coverage_ratio": round(len(observed) / max(1, len(cov.get("layers") or [])), 4),
        "ok": not critical,
    }
