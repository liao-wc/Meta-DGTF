# -*- coding: utf-8 -*-
"""架构视图：run 契约投影 + 架构卡模型 + 稳定摘要。"""
from __future__ import annotations

from dgtf_engine.sa.arch import contracts


def architecture_model() -> dict:
    return {
        "schema": contracts.SCHEMA,
        "pipeline": [x["title"] for x in contracts.LAYERS],
        "layers": [dict(x) for x in contracts.LAYERS],
        "stage_ids": list(contracts.STAGE_IDS),
        "engines": list(contracts.ADAPTER_NAMES),
        "engine_intents": list(contracts.ENGINE_NAMES),
        "backends": list(contracts.ADAPTER_NAMES),
        "policy": {"mode": "staged", "audit": "five_stage",
                   "publication": "staging_to_publish",
                   "output": "hybrid", "external": "human_signoff_required"},
    }


def _layers_map(arch: dict) -> dict:
    rows = {}
    for x in (arch or {}).get("layers") or []:
        if isinstance(x, dict) and x.get("layer") is not None:
            rows[str(x["layer"])] = x
    return rows


def run_brief(arch: dict) -> dict:
    a = dict(arch or {})
    layers = _layers_map(a)
    executed = sum(1 for x in layers.values()
                   if x.get("status") in ("executed", "legacy"))
    return {
        "run_id": str(a.get("run_id") or ""),
        "status": str(a.get("status") or ""),
        "legacy": bool(a.get("legacy")),
        "layers_total": len(contracts.LAYER_IDS),
        "layers_executed": executed,
        "audit": str((a.get("audit") or {}).get("status") or ""),
        "published": bool((a.get("publication") or {}).get("published")),
        "external": str((a.get("external") or {}).get("status") or ""),
        "replay_key": str((a.get("acceptance") or {}).get("replay_key") or ""),
        "native": dict((a.get("native") or {})),
    }


def to_dispatch_result(arch: dict) -> dict:
    """App/backend_dispatch 兼容出口。

    ok 只在“有答案且审计没有 fail”时为 True；发布被阻断但答案存在时
    stop_reason 会明确写 published_blocked/audit_blocked，不制造假成功。
    """
    a = dict(arch or {})
    audit = dict(a.get("audit") or {})
    engine = dict(a.get("engine") or {})
    final = str(a.get("answer") or "")
    audit_fail = str(audit.get("status") or "") == "fail"
    ok = bool(final.strip()) and not audit_fail
    stop = str(a.get("stop_reason") or "")
    if not ok:
        if audit_fail:
            stop = "audit_blocked"
        elif not final.strip():
            stop = stop or "empty_answer"
    return {
        "ok": ok,
        "answer": final,
        "backend": str(engine.get("backend") or ""),
        "stop_reason": stop or ("ok" if ok else "all_failed"),
        "plan": dict((a.get("decision") or {}).get("plan") or {}),
        "attempts": list(engine.get("attempts") or []),
        "evidence": list(engine.get("evidence") or []),
        "tools": int(engine.get("tools") or 0),
        "output": str(engine.get("output") or ""),
        "meta": {"engine": engine.get("name") or "",
                 "fallback_from": engine.get("fallback_from") or "",
                 "degraded": bool(a.get("degraded")),
                 "legacy": bool(a.get("legacy"))},
        "arch": a,
    }