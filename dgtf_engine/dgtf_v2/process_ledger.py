# -*- coding: utf-8 -*-
"""层间依赖与过程账本：每层输入来自哪里、产物是什么、是否达标。"""
from __future__ import annotations
from collections import Counter

LAYERS = ("0", "1", "both", "all")
DEPS = {"0": ["external_facets"], "1": ["0", "external_facets"],
        "both": ["0", "1"], "all": ["0", "1", "both"]}


def _v(views, e):
    return (views or {}).get(e) or {}


def _evidence(pools):
    out = []
    for p in (pools or {}).values():
        _res = (p.get("web_results") if isinstance(p, dict)
                else getattr(p, "web_results", None)) or []
        for w in _res:
            if isinstance(w, dict):
                out.append(w)
    return out


def _fact_verified(packed: dict) -> bool:
    """事实门是否已给出来源可信的 answered 结论（无硬缺口）。"""
    _dt = packed.get("decision_trace") or {}
    if str(_dt.get("question_type")) != "fact":
        return False
    card = (_dt.get("fact_card") or {})
    if str(card.get("status")) != "answered":
        return False
    if not (card.get("official_evidence_ids") or []):
        return False
    _hard = ("conflict_unresolved", "insufficient_evidence", "no_query",
             "search_error", "no_record", "question_token_not_in_evidence")
    gaps = [str(g) for g in (card.get("gaps") or [])]
    return not any(g in _hard or g.startswith("uncovered:") for g in gaps)


def build_ledger(packed: dict) -> dict:
    views = packed.get("views") or {}
    pools = packed.get("pools") or {}
    evs = _evidence(pools)
    ev_ids = [str(x.get("id") or "") for x in evs if x.get("id")]
    facet_n = Counter(str(x.get("facet") or "") for x in evs
                      if x.get("facet"))
    official = sum(1 for x in evs if x.get("used_as") == "evidence"
                   or x.get("official"))
    refs = [x for x in evs if str(x.get("tier") or "") == "reference"
            or str(x.get("used_as") or "") == "reference"]
    layers = {}
    _notes: dict = {}
    for e in LAYERS:
        v = _v(views, e)
        fc = (packed.get("fact_contract") or {}).get("layers", {}).get(e) or {}
        dp = v.get("decidable_product") or {}
        # [v1.30.1] layer-1 citations 在 pools["1"].sub_questions；views 只是渲染副本。
        _p = pools.get(e) if isinstance(pools, dict) else {}
        _p = _p if isinstance(_p, dict) else {}
        cites = 0
        _sqs = list(v.get("sub_questions") or [])
        if not _sqs:
            _sqs = list(_p.get("sub_questions") or [])
        for sq in _sqs:
            if isinstance(sq, dict):
                cites += len(sq.get("citations") or sq.get("evidence") or [])
        if e == "0":
            product = str(v.get("manifest") or "")
            ok = bool(product) and bool(fc.get("ok", True))
            if facet_n and not any(facet_n.get(k) for k in
                                   ("history", "changes", "features", "naming")):
                ok = False
        elif e == "1":
            product = str(dp.get("answer") or v.get("manifest") or "")
            _aud = v.get("decidability_audit") or {}
            # ★ [Round 21] 审计「已修复行」（after≠before）不再阻断：审计的价值
            #   是把越权断言改正；改正后的层已无 overclaim。仅未修复行计阻断。
            _rows = list(_aud.get("rows") or [])
            _repaired = sum(1 for _r in _rows
                            if isinstance(_r, dict) and _r.get("issue")
                            and str(_r.get("after")) != str(_r.get("before")))
            _unrepaired = max(0, int(_aud.get("bad") or 0) - _repaired)
            # [v1.30.1] n=0/empty 表示本轮没做审计，不能当成「标准失败」。
            # ★ [Round 89] 与 Round 21 注释同义：审计的价值是把越权断言改正。
            #   「所有 bad 行都已修复（after≠before）」时，status 仍可能是 unverified
            #   （审计只做了降级/改写，没有外部核验），不能因此把已修复的层判成不达标。
            _all_bad_repaired = (int(_aud.get("bad") or 0) > 0
                                 and _repaired == int(_aud.get("bad") or 0))
            _aud_ok = ((not _aud) or (
                _unrepaired == 0 and (
                    int(_aud.get("n") or 0) == 0
                    or _all_bad_repaired
                    or _aud.get("status") in ("verified", "mixed"))))
            ok = bool(product) and bool(fc.get("ok", True)) and (
                cites > 0 or not evs or bool(ev_ids)) and _aud_ok
        elif e == "both":
            product = str(v.get("collision") or v.get("manifest") or "")
            ok = bool(product) and bool(fc.get("ok", True))
        else:
            product = str(v.get("decision") or v.get("summary")
                          or v.get("manifest") or "")
            mc = v.get("meta_closure") or {}
            _allc = packed.get("all_closure")
            if not isinstance(_allc, dict):
                _allc = v.get("all_closure") or {}
            _all_solid = bool(
                isinstance(_allc, dict)
                and _allc.get("ok") is True
                and float(_allc.get("closure_completeness") or 0) >= 1.0
                and not (_allc.get("gaps") or [])
                and (_allc.get("actions") or [])
                and (_allc.get("residual_risks") or []))
            _waived = bool(mc.get("clean") is False
                           and (_fact_verified(packed) or _all_solid))
            ok = bool(product) and bool(fc.get("ok", True)) and (
                bool(mc.get("clean", True)) or _waived)
            if _waived:
                _notes["closure_waived"] = True
                _notes["closure_unsettled"] = int(mc.get("unsettled") or 0)
        layers[e] = {
            "rounds": int(v.get("rounds_run") or 0),
            "product_chars": len(product),
            "product": product[:300],
            "standard_ok": bool(ok),
            "fact_ok": bool(fc.get("ok", True)),
            "citations": cites,
            "decidability": (v.get("decidability_audit") or {}).get("status"),
            "decidability_bad": int((v.get("decidability_audit") or {}).get(
                "bad") or 0),
            "external_refs": len(ev_ids) if e in ("0", "1") else 0,
            "external_reference": len([x for x in evs if str(
                x.get("tier") or "") == "reference"]) if e in ("0", "1") else 0,
            "evidence_ids": ev_ids[:8] if e in ("0", "1") else [],
            "deps": list(DEPS[e]),
            "inputs": ["external_facets"] if e == "0" else list(DEPS[e]),
        }
    soul = {
        "identity": "元DGTF",
        "spiral": {e: layers[e]["rounds"] for e in LAYERS},
        "dependencies": {e: list(DEPS[e]) for e in LAYERS},
        "input_shape": {"question": str(packed.get("question") or ""),
                        "route": packed.get("route"),
                        "evidence_n": len(evs)},
        "output_shape": {"layers": list(LAYERS),
                         "answer_ready": bool(
                             (packed.get("decision_trace") or {}).get(
                                 "answer_ready"))},
        "standard_all": all(x["standard_ok"] for x in layers.values()),
        "facets": dict(facet_n),
        "external_official": official,
        "external_reference": len(refs),
        "external_confidence_avg": round(
            sum(float(x.get("confidence") or 0) for x in evs)
            / max(1, len(evs)), 4),
    }
    return {"layers": layers, "soul": soul, "notes": _notes,
            "standard_all": soul["standard_all"]}


__all__ = ["build_ledger", "LAYERS", "DEPS"]
