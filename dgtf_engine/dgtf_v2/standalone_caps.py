# -*- coding: utf-8 -*-
"""V2 standalone 高级能力适配：auto mode / choice / external / signoff / EML / ckpt / quality。"""
from __future__ import annotations

import json
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def caps_cfg(cfg: dict) -> dict:
    v2 = ((cfg.get("scheduler") or {}).get("v2") or {})
    caps = v2.get("capabilities")
    if not isinstance(caps, dict):
        caps = {}
    keys = ("auto_mode", "choice_solver", "external_validation",
            "human_signoff", "eml", "checkpoint", "quality_audit")
    return {k: bool(caps.get(k, True)) for k in keys}


def auto_plan(question: str, cfg: dict) -> dict:
    try:
        from dgtf_v2.mode_fusion import plan_for_input
        return plan_for_input(question, {})
    except Exception as exc:  # noqa: BLE001
        return {"schema": "dgtf.mode_plan.v1", "error": str(exc)}


def choice_solve(question: str, doc: dict) -> dict:
    try:
        from dgtf_v2.choice_solver import solve
        out = solve(question)
        if not isinstance(out, dict):
            return {"ok": False, "reason": "solver_no_dict"}
        doc["choice_solver"] = out
        if out.get("ok") and str(out.get("answer") or "").strip():
            ans = str(out.get("answer") or "")
            q = doc.setdefault("quality", {})
            asum = q.setdefault("answer_summary", {})
            asum["answer"] = ans
            asum["answer_quality"] = "verified_choice"
            asum["answer_status"] = "choice_solver_direct"
            asum["answer_source"] = "choice_solver"
            asum["answer_ready"] = bool(q.get("process_ready"))
            q["answer_quality"] = "verified_choice"
            q["answer_status"] = "choice_solver_direct"
            q["answer_source"] = "choice_solver"
            q["answer_ready"] = bool(q.get("process_ready"))
            doc["answer_summary"] = asum
            doc["answer_source"] = "choice_solver"
            doc["answer_status"] = "choice_solver_direct"
        return out
    except Exception as exc:  # noqa: BLE001
        doc["choice_solver"] = {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc)}
        return doc["choice_solver"]


def external_validate(doc: dict) -> dict:
    try:
        # 完整 V1 外部验证链：规则 / AI 双评 / benchmark / guardian（含 App DSH 端点）
        from dgtf_v2.external_pipeline import validate_at_generation
        doc = validate_at_generation(doc) or doc
        out = doc.get("external_validation") or {}
        if not out:
            from dgtf_v2.external_validation import auto_validate
            out = auto_validate(doc)
            doc["external_validation"] = out
        return out
    except Exception as exc:  # noqa: BLE001
        doc["external_validation"] = {"status": "unverified",
                                      "error": "%s: %s" % (type(exc).__name__, exc)}
        return doc["external_validation"]


def human_signoff(doc: dict, enabled: bool = True) -> dict:
    if not enabled:
        return {}
    ext = doc.get("external_validation") or {}
    if ext.get("human_signoff_required") is not True:
        return {}
    try:
        from dgtf_v2.human_signoff import make_request
        req = make_request(doc, persist=True)
        doc["human_signoff_request"] = {
            "run_id": req.get("run_id"), "status": req.get("status"),
            "authority": req.get("authority"), "allowed_labels": req.get("allowed_labels")}
        return req
    except Exception as exc:  # noqa: BLE001
        doc["human_signoff_request"] = {"error": "%s: %s" % (type(exc).__name__, exc)}
        return {}


def memory_record(doc: dict, enabled: bool = True) -> None:
    if not enabled:
        return
    try:
        from dgtf_v2.memory import MemoryLake
        p = ROOT / "dgtf_memory" / "v2_events.jsonl"
        lake = MemoryLake(p)
        asum = (doc.get("quality") or {}).get("answer_summary") or {}
        lake.append(run_id=str(doc.get("id") or ""), plane="episodic",
                    layer=str((doc.get("v2_execution") or {}).get("order") or ""),
                    kind="run", key=str(doc.get("question") or "")[:120],
                    payload={"answer": str(asum.get("answer") or "")[:1000],
                             "quality": str(asum.get("answer_quality") or ""),
                             "tokens": int(doc.get("llm_tokens") or 0)},
                    provenance=["v2_standalone"])
        doc["eml"] = {"path": str(p), "events": len(lake.events)}
    except Exception as exc:  # noqa: BLE001
        doc["eml"] = {"error": "%s: %s" % (type(exc).__name__, exc)}


def checkpoint_save(doc: dict, enabled: bool = True) -> None:
    if not enabled:
        return
    try:
        d = ROOT / "dgtf_memory" / "v2_ckpt"
        d.mkdir(parents=True, exist_ok=True)
        rid = str(doc.get("id") or "")
        if not rid:
            return
        p = d / (rid + ".json")
        p.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
        doc["checkpoint"] = {"path": str(p), "resumable": True,
                             "note": "standalone checkpoint; resume reads this doc"}
    except Exception as exc:  # noqa: BLE001
        doc["checkpoint"] = {"error": "%s: %s" % (type(exc).__name__, exc)}


def quality_audit(doc: dict) -> None:
    try:
        from dgtf_v2.core_duty import audit_packed
        doc["core_audit"] = audit_packed(doc)
    except Exception as exc:  # noqa: BLE001
        doc["core_audit"] = {"error": "%s: %s" % (type(exc).__name__, exc)}
    try:
        from dgtf_v2.decidability_audit import annotate
        for e, v in (doc.get("views") or {}).items():
            if isinstance(v, dict):
                annotate(v, evidence=doc.get("external_evidence") or [],
                         fact_answer=str((doc.get("fact_card") or {}).get("answer") or ""))
        doc["decidability_audit"] = {e: (v.get("decidability_audit") or {})
                                     for e, v in (doc.get("views") or {}).items()
                                     if isinstance(v, dict)}
    except Exception as exc:  # noqa: BLE001
        doc["decidability_audit"] = {"error": "%s: %s" % (type(exc).__name__, exc)}


def apply(doc: dict, cfg: dict) -> dict:
    caps = caps_cfg(cfg)
    if caps.get("auto_mode"):
        doc["auto_mode"] = auto_plan(str(doc.get("question") or ""), cfg)
    if caps.get("quality_audit"):
        quality_audit(doc)
    if caps.get("choice_solver"):
        choice_solve(str(doc.get("question") or ""), doc)
    if caps.get("external_validation"):
        external_validate(doc)
    if caps.get("human_signoff"):
        human_signoff(doc, True)
    if caps.get("eml"):
        memory_record(doc, True)
    if caps.get("checkpoint"):
        checkpoint_save(doc, True)
    return doc
