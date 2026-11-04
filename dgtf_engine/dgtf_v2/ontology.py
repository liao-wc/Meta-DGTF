# -*- coding: utf-8 -*-
"""DGTF 本体映射 v0.1：把运行产物翻译成符号读数（只记录，不评分）。

原则：
- 0 不是失败；把 0 分成诚实未知/证据不足/预算截断/流程失败；
- & 只看保留了多少张力，不奖励“消解干净”；
- all 区分 closure / reconstruction；
- 道审永远是 pending_human，不给“道”打分。
"""
from __future__ import annotations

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
    return {"answer_ready": ar, "answer_quality": aq,
            "reason": reason[:160], "categories": sorted(set(cats))}


def tension_preservation(packed: dict) -> dict:
    layers = _d(_d(packed.get("decision_trace")).get("layers"))
    both = _d(layers.get("both"))
    threads = len(_l(both.get("threads")))
    duels = len(_l(both.get("duel_suspensions")))
    res = len(_l(_d(packed.get("all_closure")).get("residual_risks")))
    return {"both_entered": bool(both.get("entered")),
            "threads": threads, "duel_suspensions": duels,
            "residual_risks": res,
            "unresolved_kept": threads + duels,
            "note": "计数，不判优劣；保留多≠质量高"}


def integration(packed: dict) -> dict:
    ac = _d(packed.get("all_closure"))
    actions = len(_l(ac.get("actions")))
    not_do = len(_l(ac.get("not_do")))
    res = len(_l(ac.get("residual_risks")))
    conf = ac.get("confidence")
    mode = "reconstruction" if (res > 0 or not_do > 0) else "closure_candidate"
    return {"entered": bool(ac), "actions": actions, "not_do": not_do,
            "residual_risks": res, "confidence": conf, "mode": mode,
            "note": "closure_candidate 不等于“完成”；residual/not_do 为 0 时只记候选"}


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

