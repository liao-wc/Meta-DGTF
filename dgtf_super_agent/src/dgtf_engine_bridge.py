"""Reuse safe read-only DGTF-V2 helpers from the Super Agent route."""
from __future__ import annotations

import sys
from pathlib import Path

_ENGINE_READY = False


def _ensure_engine():
    global _ENGINE_READY
    if _ENGINE_READY:
        return
    root = Path(__file__).resolve().parents[2]
    p = root / "dgtf_engine"
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))
    _ENGINE_READY = True


def _packed(task, lanes, pools, answer):
    views = {}
    pool_map = {}
    for lane in ("0", "1", "both", "all"):
        data = (lanes or {}).get(lane) or {}
        out = str(data.get("output") or "")
        views[lane] = {"output": out, "answer": out,
                       "closure": data.get("closure") or {}}
        p = (pools or {}).get(lane) or {}
        pool_map[lane] = {
            "candidates": list((p.get("candidates") or {}).get("sample") or []),
            "sub_questions": list((p.get("sub_questions") or {}).get("sample") or []),
            "web_results": list((p.get("web_results") or {}).get("sample") or []),
            "threads": list((p.get("threads") or {}).get("sample") or []),
            "actions": list((p.get("actions") or {}).get("sample") or []),
            "evidence": list((p.get("evidence") or {}).get("sample") or []),
        }
    return {"task": task, "views": views, "pools": pool_map,
            "answer": str(answer or "")}


def engine_prepare(task):
    """Run fact/query analysis before the route starts."""
    _ensure_engine()
    out = {"ok": True, "profile": "", "queries": [], "warnings": []}
    try:
        from dgtf_v2.fact_flow import classify_question, extract_queries
        prof = classify_question(str(task or ""))
        out["profile"] = getattr(prof, "kind", "") or str(prof)[:120]
        out["queries"] = list(extract_queries(str(task or ""), limit=3) or [])
    except Exception as exc:
        out["ok"] = False
        out["warnings"].append("%s: %s" % (type(exc).__name__, exc))
    return out


def run_engine_bridge(task, lanes, pools, answer, quality=None):
    """Run safe, side-effect-free DGTF helpers and return a report."""
    _ensure_engine()
    packed = _packed(task, lanes, pools, answer)
    report = {"ok": True, "modules": {}, "repairs": [], "warnings": []}

    def _call(name, fn):
        try:
            report["modules"][name] = fn()
        except Exception as exc:
            report["modules"][name] = {"error": "%s: %s" % (type(exc).__name__, exc)}
            report["warnings"].append(name)

    def _core_duty():
        from dgtf_v2.core_duty import repair_packed
        fixed, repairs = repair_packed(packed)
        report["repairs"] = list(repairs or [])
        return {"repairs": len(report["repairs"])}

    def _channel_memory():
        from dgtf_v2.channel_memory import channel_metrics
        return channel_metrics(packed["views"], packed["pools"], quality or {})

    def _process_ledger():
        from dgtf_v2.process_ledger import build_ledger
        led = build_ledger(packed)
        if isinstance(led, dict):
            return {"keys": sorted(led.keys())[:20]}
        return {"value": str(led)[:500]}

    def _fact_flow():
        from dgtf_v2.fact_flow import classify_question, extract_queries
        prof = classify_question(str(task or ""))
        return {"profile": getattr(prof, "kind", "") or str(prof)[:200],
                "queries": list(extract_queries(str(task or ""), limit=3) or [])}

    def _answer_gates():
        from dgtf_v2.answer_gates import evaluate, should_block
        gates = evaluate(str(task or ""), str(answer or ""))
        return {"block": bool(should_block(gates)),
                "keys": sorted(dict(gates or {}).keys())[:20]}

    def _answer_hygiene():
        from dgtf_v2.answer_hygiene import guard
        return guard(packed, str(answer or ""))

    def _quality():
        from dgtf_v2.quality_definition import definition, rubric_quality
        return {"definition": definition(), "rubric": rubric_quality(100.0)}

    def _provenance():
        from dgtf_v2.provenance import engine_version, question_fingerprint
        return {"engine": engine_version(),
                "fingerprint": question_fingerprint(str(task or ""))}

    def _answer_candidates():
        from dgtf_v2.answer_candidates import extract
        rows = extract(str(task or ""), packed["views"], str(answer or ""), limit=5)
        return {"count": len(rows or [])}

    for name, fn in (("core_duty", _core_duty),
                     ("channel_memory", _channel_memory),
                     ("process_ledger", _process_ledger),
                     ("fact_flow", _fact_flow),
                     ("answer_gates", _answer_gates),
                     ("answer_hygiene", _answer_hygiene),
                     ("quality_definition", _quality),
                     ("provenance", _provenance),
                     ("answer_candidates", _answer_candidates)):
        _call(name, fn)
    report["ok"] = not bool(report["warnings"])
    return report
