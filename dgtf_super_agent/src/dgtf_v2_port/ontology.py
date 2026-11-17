# -*- coding: utf-8 -*-
"""DGTF 本体映射 v0.1：把运行产物翻译成符号读数（只记录，不评分）。

原则：
- 0 不是失败；把 0 分成诚实未知/证据不足/预算截断/流程失败；
- & 只看保留了多少张力，不奖励“消解干净”；
- all 区分 closure / reconstruction；
- 道审永远是 pending_human，不给“道”打分。
"""
from __future__ import annotations

from .state_signals import classify as classify_semantic

import json
import re
from pathlib import Path

CHARTER_VERSION = "0.1"
SCHEMA = "dgtf.ontology.report.v0.1"

ZERO_HONEST = ("证据", "未知", "不可判定", "留白", "未覆盖", "无官方", "不足")
ZERO_TRUNC = ("体力耗尽", "预算", "截断")
ZERO_FAIL = ("失败", "错误", "异常", "崩溃")
TRAVERSALS = ("descend", "ascend", "dialectic")


def _d(x) -> dict:
    return x if isinstance(x, dict) else {}


def _l(x) -> list:
    return x if isinstance(x, list) else []


def classify_zero(packed: dict) -> dict:
    q = _d(packed.get("quality"))
    ar = q.get("answer_ready")
    aq = str(q.get("answer_quality") or "")
    reason = str(q.get("answer_ready_reason") or "")
    cats = []
    if ar is False:
        if any(k in reason for k in ZERO_TRUNC):
            cats.append("budget_truncation")
        if any(k in reason for k in ZERO_FAIL):
            cats.append("process_failure")
        if any(k in reason for k in ZERO_HONEST):
            cats.append("honest_unknown")
        if not cats:
            cats.append("unclassified_zero")
    cats = sorted(set(cats))
    n = len(cats)
    honest = 1 if "honest_unknown" in cats else 0
    return {"answer_ready": ar, "answer_quality": aq,
            "reason": reason[:160], "categories": cats,
            "n_events": n,
            "honest_unknown_n": honest,
            "integrity_ratio": (round(honest / n, 4) if n else None),
            "ratio_kind": "heuristic_shadow_not_quality_score"}


def tension_preservation(packed: dict) -> dict:
    layers = _d(_d(packed.get("decision_trace")).get("layers"))
    both = _d(layers.get("both"))
    threads = len(_l(both.get("threads")))
    duels = len(_l(both.get("duel_suspensions")))
    res = len(_l(_d(packed.get("all_closure")).get("residual_risks")))
    adj = len(_l(both.get("adjudications")))
    kept = threads + duels
    denom = kept + adj
    return {"both_entered": bool(both.get("entered")),
            "threads": threads, "duel_suspensions": duels,
            "adjudications": adj, "residual_risks": res,
            "unresolved_kept": kept,
            "preservation_ratio": (round(kept / denom, 4) if denom else None),
            "ratio_kind": "heuristic_shadow_not_quality_score",
            "note": "计数，不判优劣；保留多≠质量高"}


def integration(packed: dict) -> dict:
    ac = _d(packed.get("all_closure"))
    actions = len(_l(ac.get("actions")))
    not_do = len(_l(ac.get("not_do")))
    res = len(_l(ac.get("residual_risks")))
    conf = ac.get("confidence")
    mode = "reconstruction" if (res > 0 or not_do > 0) else "closure_candidate"
    signals = res + not_do
    return {"entered": bool(ac), "actions": actions, "not_do": not_do,
            "residual_risks": res, "reconstruction_signals": signals,
            "integration_gain": None,
            "gain_measured": False,
            "confidence": conf, "mode": mode,
            "note": "closure_candidate 不等于“完成”；residual/not_do 为 0 时只记候选；gain 未测不补分"}


def generativity(packed: dict) -> dict:
    views = _d(packed.get("views"))
    probes = threads = metas = 0
    for v in views.values():
        if not isinstance(v, dict):
            continue
        probes += len(_l(v.get("probes")))
        threads += len(_l(v.get("threads")))
        metas += len(_l(v.get("meta")))
    return {"new_probes": probes, "new_threads": threads, "meta_notes": metas,
            "events_total": probes + threads + metas,
            "note": "只记生成事件数量，不声称“创造性分数”"}


def falsifiability(packed: dict) -> dict:
    ac = _d(packed.get("all_closure"))
    res = [str(x) for x in _l(ac.get("residual_risks")) if str(x).strip()]
    text = " ".join(res + [str(ac.get("decision") or "")])
    reversal = len(re.findall(r"(若|如果|除非|推翻|反例|失效|不成立)", text))
    return {"residual_risks": len(res),
            "reversal_terms": reversal,
            "has_reversal_conditions": bool(res and reversal),
            "note": "有残余风险且含反例条件才记 true；否则 false，不补分"}


def traversal(packed: dict) -> dict:
    raw = str(packed.get("traversal_policy") or
              _d(packed.get("dgtf_ontology")).get("traversal") or "")
    if raw:
        return {"policy": raw if raw in TRAVERSALS else "unknown",
                "explicit": True, "executed": True, "raw": raw}
    try:
        from .traversal import select_policy
        plan = select_policy(str(packed.get("question") or ""),
                             packed.get("route"))
        plan["explicit"] = False
        plan["note"] = ("旧产物无 traversal_policy；本项是 shadow 计划，"
                        "executed=false，未改变引擎层序")
        return plan
    except Exception:  # noqa: BLE001
        return {"policy": "legacy_common", "explicit": False,
                "executed": False,
                "note": "旧产物无 traversal_policy；共同骨架，不是三种路径"}


_LAYER_CONTRACT = {"0": "zero_contract", "1": "one_contract",
                   "both": "both_argument", "all": "all_closure"}


def layer_fidelity(packed: dict) -> dict:
    views = _d(packed.get("views"))
    route = [str(x) for x in (packed.get("route") or [])]
    rows = {}
    for e in route:
        ck = _LAYER_CONTRACT.get(e, "")
        rows[e] = {"view": bool(_d(views.get(e))),
                   "contract_key": ck,
                   "contract": bool(packed.get(ck)) if ck else False}
        rows[e]["ok"] = bool(rows[e]["view"] and rows[e]["contract"])
    return {"layers": rows, "ok_n": sum(1 for r in rows.values() if r["ok"]),
            "n": len(rows), "all_ok": bool(rows) and all(r["ok"] for r in rows.values()),
            "note": "逐层 view+contract；不是质量"}


def build_report(packed: dict) -> dict:
    z = classify_zero(packed)
    t = tension_preservation(packed)
    integ = integration(packed)
    gen = generativity(packed)
    fal = falsifiability(packed)
    rep = {"schema": SCHEMA, "charter_version": CHARTER_VERSION,
           "zero": z, "tension": t, "integration": integ,
           "generativity": gen, "falsifiability": fal,
           "traversal": traversal(packed),
           "dao": {"audited": False, "status": "pending_human",
                   "note": "道审不由模型自评完成"}}
    _ls = packed.get("layer_scheduler") if isinstance(packed.get("layer_scheduler"), dict) else {}
    rep["semantic_state"] = classify_semantic(packed)
    rep["layer_fidelity"] = layer_fidelity(packed)
    try:
        from dgtf_super_agent.src.dgtf_v2_port.answer_hygiene import report as _hyg
        rep["answer_hygiene"] = _hyg(packed)
    except Exception:  # noqa: BLE001
        rep["answer_hygiene"] = {"schema": "dgtf.answer_hygiene.v0",
                                 "clean": False, "error": "unavailable"}
    _tok = int(packed.get("llm_tokens") or 0)
    _calls = int(packed.get("llm_calls") or 0)
    _routes = len([x for x in (packed.get("route") or []) if str(x)])
    _ans_av = str(((packed.get("answer_summary") or {}).get("answer"))
                  or ((packed.get("decision_trace") or {}).get("answer"))
                  or "").strip()
    rep["answer_available"] = bool(_ans_av)
    rep["cost"] = {"tokens": _tok, "calls": _calls,
                   "layers": _routes,
                   "tokens_per_layer": round(_tok / _routes, 1) if _routes else None,
                   "calls_per_layer": round(_calls / _routes, 2) if _routes else None,
                   "note": "成本读数，不是质量"}
    rep["layer_scheduler"] = {
        "present": bool(_ls),
        "entry_policy": _ls.get("entry_policy"),
        "shadow": _ls.get("shadow"),
        "enforce": _ls.get("enforce"),
        "planned_skips": [t.get("layer") for t in (_ls.get("trace") or [])
                          if isinstance(t, dict) and t.get("action") == "skip"],
        "goal": _ls.get("goal") or {},
        "policy_source": _ls.get("policy_source") or "unknown",
        "policy_path": _ls.get("policy_path") or [],
        "added": _ls.get("added") or [],
        "note": "实时层状态机：三公式入口/终点保留；默认 shadow",
    }
    rep["audit"] = audit_report(rep)
    return rep


def audit_report(rep: dict) -> dict:
    warns = []
    z = _d(rep.get("zero"))
    if z.get("answer_ready") is False and not z.get("categories"):
        warns.append("R1: 0 未分类（可能把留白当失败）")
    t = _d(rep.get("tension"))
    if t.get("both_entered") and int(t.get("unresolved_kept") or 0) == 0:
        warns.append("R2: both 已进入但未保留任何张力读数")
    integ = _d(rep.get("integration"))
    if integ.get("mode") == "closure_candidate":
        warns.append("R3: all 可能是 closure_candidate，不等于全息完成")
    if not _d(rep.get("falsifiability")).get("has_reversal_conditions"):
        warns.append("R6: 未检出反例条件，可证伪性不足")
    if _d(rep.get("dao")).get("audited") is not True:
        warns.append("R7/R8: 道审 pending（预期，不得用分数替代）")
    return {"schema": "dgtf.ontology.audit.v0.1", "warnings": warns,
            "hard_violations": [], "ok": True,
            "note": "v0.1 只告警；不阻断推理，不冒充道审"}

