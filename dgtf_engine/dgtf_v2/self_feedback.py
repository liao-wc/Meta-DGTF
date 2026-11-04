# -*- coding: utf-8 -*-
"""both/all 自反馈 -> EML 候选（确定性，不调 LLM/网络）。"""
from __future__ import annotations
import json

from .dao_feedback import analyze as dao_analyze, candidates as dao_candidates


def _v(packed, layer):
    return ((packed.get("views") or {}).get(layer) or {})


def collect_feedback(packed: dict) -> dict:
    b = _v(packed, "both")
    a = _v(packed, "all")
    bt = b.get("threads") or []
    ba = b.get("adjudications") or []
    du = b.get("duel_suspensions") or []
    unstable = [x for x in du if str(x.get("status") or "")                 not in ("stable", "resolved", "closed")]
    mc = a.get("meta_closure") or {}
    flags = list((packed.get("quality") or {}).get("flags") or [])
    layers = {}
    for _e in ("0", "1", "both", "all"):
        _v0 = _v(packed, _e)
        _cites = 0
        for _sq in (_v0.get("sub_questions") or []):
            _cites += len(_sq.get("citations") or _sq.get("evidence") or [])
        _cites += len(_v0.get("provenance") or [])
        _stop = str(_v0.get("stop_reason") or "")
        layers[_e] = {
            "entered": bool(_v0),
            "candidates": len(_v0.get("candidates") or []),
            "amps": len(_v0.get("amps") or []),
            "threads": len(_v0.get("threads") or []),
            "citations": _cites,
            "duty": ((_v0.get("duty") or {}).get("S")
                     if isinstance(_v0.get("duty"), dict) else None),
            "actions": len(_v0.get("actions") or []),
            "flags": list(_v0.get("quality_flags") or []),
            "rounds_run": int(_v0.get("rounds_run") or 0),
            "rounds_cap": int(_v0.get("rounds_cap") or 0),
            "stop_reason": _stop,
            "cut": ("体力耗尽" in _stop),
            "goal_now": _v0.get("goal_now"),
            "goal_verdict": _v0.get("goal_verdict"),
        }
    _content = sum(v["candidates"] + v["amps"] for v in layers.values())
    _context = (sum(v["citations"] for v in layers.values())
                + len((packed.get("pools") or {}).get("1", {}).get("web_results") or []))
    _self_flags = [f for f in flags if any(k in f for k in (
        "rephrase", "self", "duty", "stagnation", "drift", "probe"))]
    channels = {"content": {"score": _content, "weak": _content < 2},
                "context": {"score": _context, "weak": _context < 1},
                "self": {"score": len(_self_flags),
                         "noisy": len(_self_flags) > 0,
                         "flags": _self_flags[:8]}}
    q = packed.get("quality") or {}
    pb = packed.get("playbook") or {}
    ea = packed.get("external_anchor") or {}
    cg = packed.get("claim_gaps") or {}
    bud = packed.get("budget") or {}
    api = packed.get("api_usage") or {}
    _used = pb.get("used") if isinstance(pb.get("used"), list) else []
    _applied = pb.get("applied") if isinstance(pb.get("applied"), list) else []
    _gates = q.get("answer_gates") or {}
    if not isinstance(_gates, dict):
        _gates = {}
    _rel = _gates.get("relevance") or {}
    _agr = _gates.get("agreement") or {}
    _rel_v = _rel.get("verdict") if isinstance(_rel, dict) else str(_rel)
    _agr_v = _agr.get("verdict") if isinstance(_agr, dict) else str(_agr)
    _sum = ea.get("summary") or {}
    _flags = list(q.get("flags") or flags)
    quality = {
        "answer_ready": q.get("answer_ready"),
        "process_ready": q.get("process_ready"),
        "answer_quality": str(q.get("answer_quality") or ""),
        "coverage": q.get("coverage"),
        "tri_ratio": q.get("tri_ratio"),
        "decision_actions": q.get("decision_actions"),
        "not_do": q.get("not_do"),
        "answer_ready_reason": str(q.get("answer_ready_reason") or "")[:160],
        "answer_gates": {
            "verdict": str(_gates.get("verdict") or ""),
            "relevance": str(_rel_v or ""),
            "agreement": str(_agr_v or ""),
            "qtype": str(_gates.get("qtype") or ""),
        },
        "flags": _flags,
        "verification": dict(q.get("verification") or {}),
    }
    budget = {
        "used_tokens": int(bud.get("used_tokens") or q.get("used_tokens") or 0),
        "hard_hit": bool(bud.get("hard_hit")),
        "effective_stop": int(bud.get("effective_stop") or 0),
        "tokens": int(packed.get("llm_tokens") or 0),
        "calls": int(packed.get("llm_calls") or 0),
        "wall_s": packed.get("duration_sec"),
    }
    eml = {
        "mode": str(pb.get("mode") or ""),
        "used_n": len(_used),
        "applied_n": len(_applied),
        "applied_keys": [str((x.get("action") or {}).get("key") or "")
                         for x in _applied][:12],
        "gated_out_n": len(pb.get("gated_out") or []),
        "promoted_n": len(pb.get("promoted") or []),
        "retired_n": len(pb.get("retired") or []),
        "strengthen": dict(pb.get("strengthen") or {}),
    }
    claim_gaps = {
        "resolved": int(cg.get("resolved") or 0)
        if not isinstance(cg.get("resolved"), list) else len(cg.get("resolved") or []),
        "unresolved": int(cg.get("unresolved") or 0)
        if not isinstance(cg.get("unresolved"), list) else len(cg.get("unresolved") or []),
    }
    evidence = {
        "anchors": int(ea.get("anchors") or 0),
        "anchor_claims": int(ea.get("claims") or 0),
        "supported": int(_sum.get("supported") or 0),
        "conflicted": int(_sum.get("conflicted") or 0),
        "unmatched": int(_sum.get("unmatched") or 0),
        "anchor_error": str(ea.get("error") or "")[:160],
        "web_results": len(((packed.get("pools") or {}).get("1") or {}).get("web_results") or []),
        "search_calls": int(api.get("search_calls") or 0),
        "fetch_calls": int(api.get("fetch_calls") or 0),
        "fetch_fails": int(api.get("fetch_fails") or 0),
    }
    context = {
        "route": list(packed.get("route") or []),
        "mode": str((packed.get("dispatch") or {}).get("_parallel_mode") or ""),
        "question_type": str((packed.get("decision_trace") or {}).get("question_type") or ""),
        "rounds": dict(packed.get("rounds") or {}),
    }
    probes = {
        "probe_skipped": sum(int((_v0 or {}).get("probe_skipped") or 0)
                             for _v0 in (_v(packed, e) for e in ("0", "1", "both", "all"))),
        "probe_flags": [f for f in _flags if "probe" in str(f).lower()],
    }
    cache = dict(packed.get("cache") or packed.get("cache_prediction") or {})
    goal_readings = {e: {"goal_now": layers[e].get("goal_now"),
                         "goal_verdict": layers[e].get("goal_verdict")}
                     for e in ("0", "1", "both", "all")}
    return {
        "quality": quality,
        "budget": budget,
        "eml": eml,
        "claim_gaps": claim_gaps,
        "evidence": evidence,
        "context": context,
        "probes": probes,
        "cache": cache,
        "goal_readings": goal_readings,
        "both": {
            "threads": len(bt), "adjudications": len(ba),
            "third": bool(b.get("collision") or b.get("manifest")),
            "duel_suspensions": len(du), "unstable_suspensions": len(unstable),
            "structural_saturation": "结构饱和" in str(
                b.get("stop_primary") or b.get("stop_reason") or ""),
        },
        "all": {
            "clean": bool(mc.get("clean")),
            "leftover": int(mc.get("leftover") or 0),
            "residual": len(a.get("residual_risks") or []),
            "provenance": len(a.get("provenance") or []),
            "actions": len(a.get("actions") or []),
            "decision": bool(str(a.get("decision") or "").strip()),
            "closure_gap": "all_closure_gaps" in flags,
            "core_gap": "core_audit_gaps" in flags,
        },
        "flags": flags,
        "layers": layers,
        "channels": channels,
        "research_audit": dict(packed.get("decidability_audit") or {}),
        "facets": dict(((packed.get("process_ledger") or {}).get(
            "soul") or {}).get("facets") or {}),
        "recall_n": int(((packed.get("recall") or {}).get("n") or 0)),
        "process_standard": bool((packed.get("process_ledger") or {}).get(
            "standard_all")),
        "process_ledger": dict(packed.get("process_ledger") or {}),
        "api_usage": dict(packed.get("api_usage") or {}),
        "knowledge": dict((packed.get("knowledge_echo") or {}).get("stats")
                          or {}),
        "dao": dao_analyze(packed),
    }


def candidates(packed: dict) -> list:
    s = collect_feedback(packed)
    b, a = s["both"], s["all"]
    rid = str(packed.get("id") or "")
    out = []
    if b["threads"] and (b["unstable_suspensions"] or not b["third"]):
        out.append({"kind": "schedule",
                    "cond": {"issue": "both_unresolved"},
                    "action": {"key": "rounds_delta", "layer": "both",
                               "delta": 1},
                    "readings": {"before": {"both_threads": b["threads"],
                                            "unstable": b["unstable_suspensions"]},
                                 "after": {"both_threads": "期望收敛"}},
                    "why": "both 仍有未裁定张力/未稳定悬置"})
    if b["threads"] >= 3:
        out.append({"kind": "probe",
                    "cond": {"issue": "both_tension_high"},
                    "action": {"key": "thinking_hint",
                               "stages": ["ing", "adjudicate_sub_tristate"],
                               "value": "enabled"},
                    "readings": {"before": {"both_threads": b["threads"]},
                                 "after": {"tension": "期望下降"}},
                    "why": "both 张力多 ⇒ 加深对撞/裁决思考"})
    if (not a["clean"]) or a["leftover"] or a["closure_gap"]:
        out.append({"kind": "schedule",
                    "cond": {"issue": "all_closure_gap"},
                    "action": {"key": "rounds_delta", "layer": "all",
                               "delta": 1},
                    "readings": {"before": {"clean": a["clean"],
                                            "leftover": a["leftover"],
                                            "closure_gap": a["closure_gap"]},
                                 "after": {"clean": "期望 true"}},
                    "why": "all 闭环不干净/有遗留"})
    if a["residual"] or a["core_gap"]:
        out.append({"kind": "probe",
                    "cond": {"issue": "all_residual"},
                    "action": {"key": "carve_first", "layers": ["all"]},
                    "readings": {"before": {"residual": a["residual"],
                                            "core_gap": a["core_gap"]},
                                 "after": {"residual": "期望下降"}},
                    "why": "all 有残余风险/核心缺口"})
    if a["decision"] and not a["actions"]:
        out.append({"kind": "guard",
                    "cond": {"issue": "all_actions_missing"},
                    "action": {"key": "action_hint", "name": "landing_decision",
                               "value": True},
                    "readings": {"before": {"actions": 0,
                                            "decision": True},
                                 "after": {"actions": "期望 >0"}},
                    "why": "all 有决策但无动作 ⇒ 打开落地决策"})
    # 过程账本未全达标：不能只让 memory 强化，要给下一跑结构动作。
    _pl = s.get("process_ledger") or {}
    if _pl and not _pl.get("standard_all"):
        _bad_layers = [e for e, r in (_pl.get("layers") or {}).items()
                       if not (r or {}).get("standard_ok")]
        out.append({"kind": "guard",
                    "cond": {"issue": "process_standard_gap"},
                    "action": {"key": "thinking_hint",
                               "stages": ["self_check", "manifest"],
                               "value": "enabled"},
                    "readings": {"before": {"layers": _bad_layers[:4]},
                                 "after": {"standard_all": "期望 true"}},
                    "why": "过程账本有层未达标 ⇒ 加深自检/清单，先补结构"})
    # 研究审计：未证项必须进 EML，而不是只留在产物里。
    _aud = s.get("research_audit") or {}
    if _aud.get("status") == "empty":
        out.append({"kind": "probe",
                    "cond": {"issue": "research_audit_empty"},
                    "action": {"key": "thinking_hint",
                               "stages": ["decompose_normal",
                                          "assess_decidability"],
                               "value": "enabled"},
                    "readings": {"before": {"status": "empty", "n": 0},
                                 "after": {"status": "期望有可审计产物"}},
                    "why": "研究层无可审计产物 ⇒ 下一跑先做结构化分解/判定"})
    if int(_aud.get("bad") or 0) > 0:
        out.append({"kind": "guard",
                    "cond": {"issue": "research_decidability_unverified"},
                    "action": {"key": "thinking_hint",
                               "stages": ["assess_decidability",
                                          "adjudicate_sub_tristate"],
                               "value": "enabled"},
                    "readings": {"before": {"bad": int(_aud.get("bad") or 0),
                                            "n": int(_aud.get("n") or 0)},
                                 "after": {"bad": "期望下降"}},
                    "why": "研究层有未证判定 ⇒ 加深可判定性与裁决思考"})
    # 0 层侧面为空：下一跑提高 facet 检索数。
    _fc = s.get("facets") or {}
    if not _fc and (packed.get("question") if isinstance(packed, dict) else ""):
        out.append({"kind": "probe",
                    "cond": {"issue": "facet_empty"},
                    "action": {"key": "config_hint",
                               "key_name": "external_input.facet_queries",
                               "value": 4},
                    "readings": {"before": {"facets": 0},
                                 "after": {"facets": "期望 >0"}},
                    "why": "0 层侧面为空 ⇒ 下一跑提高侧面检索数"})
    ch = s.get("channels") or {}
    if (ch.get("content") or {}).get("weak"):
        out.append({"kind": "schedule",
                    "cond": {"issue": "content_channel_weak"},
                    "action": {"key": "rounds_delta", "layer": "0",
                               "delta": 1},
                    "readings": {"before": {"content_score":
                                            (ch.get("content") or {}).get("score")},
                                 "after": {"content": "期望上升"}},
                    "why": "content 通道产物过少 ⇒ 修行层多一圈"})
    if (ch.get("context") or {}).get("weak"):
        out.append({"kind": "probe",
                    "cond": {"issue": "context_channel_weak"},
                    "action": {"key": "carve_first", "layers": ["1", "all"]},
                    "readings": {"before": {"context_score":
                                            (ch.get("context") or {}).get("score")},
                                 "after": {"context": "期望上升"}},
                    "why": "context 通道无引用/证据 ⇒ 研究/元层优先补证据"})
    if (ch.get("context") or {}).get("weak"):
        out.append({"kind": "guard",
                    "cond": {"issue": "context_web_on_demand"},
                    "action": {"key": "web_hint",
                               "stages": ["research_evidence",
                                          "research_precedent",
                                          "duel_arbitration"],
                               "value": True},
                    "readings": {"before": {"context_score":
                                            (ch.get("context") or {}).get("score")},
                                 "after": {"context": "期望上升"}},
                    "why": "context 通道无证据 ⇒ 按需放开取证/先例/仲裁联网"})
    if (ch.get("self") or {}).get("noisy"):
        out.append({"kind": "guard",
                    "cond": {"issue": "self_channel_noisy"},
                    "action": {"key": "thinking_hint",
                               "stages": ["self_check", "manifest"],
                               "value": "enabled"},
                    "readings": {"before": {"self_flags":
                                            (ch.get("self") or {}).get("flags")},
                                 "after": {"flags": "期望下降"}},
                    "why": "self 通道出现复述/职责/停滞线索 ⇒ 加深自检与清单"})
    # 0/1 层显式自反馈：不靠通道聚合，按层读数给动作。
    _l0 = (s.get("layers") or {}).get("0") or {}
    _l1 = (s.get("layers") or {}).get("1") or {}
    if (_l0.get("candidates", 0) + _l0.get("amps", 0)) < 2:
        out.append({"kind": "schedule",
                    "cond": {"issue": "layer0_yield_low"},
                    "action": {"key": "rounds_delta", "layer": "0",
                               "delta": 1},
                    "readings": {"before": {"candidates": _l0.get("candidates"),
                                            "amps": _l0.get("amps")},
                                 "after": {"candidates": "期望上升"}},
                    "why": "0 层候选/& 过少 ⇒ 修行层多一圈显形"})
    if _l0.get("duty") is not None and float(_l0.get("duty")) < 0.35:
        out.append({"kind": "probe",
                    "cond": {"issue": "layer0_duty_short"},
                    "action": {"key": "carve_first", "layers": ["0"]},
                    "readings": {"before": {"duty_S": _l0.get("duty")},
                                 "after": {"duty_S": "期望上升"}},
                    "why": "0 层职责不足 ⇒ 优先雕修行层"})
    if _l0.get("flags"):
        out.append({"kind": "guard",
                    "cond": {"issue": "layer0_self_noise"},
                    "action": {"key": "thinking_hint",
                               "stages": ["self_check", "phase_probe"],
                               "value": "enabled"},
                    "readings": {"before": {"flags": _l0.get("flags")[:6]},
                                 "after": {"flags": "期望下降"}},
                    "why": "0 层自检/复述线索 ⇒ 加深自检与阶段探针"})
    if _l1.get("citations", 0) < 1:
        out.append({"kind": "probe",
                    "cond": {"issue": "layer1_citation_low"},
                    "action": {"key": "carve_first", "layers": ["1"]},
                    "readings": {"before": {"citations": _l1.get("citations")},
                                 "after": {"citations": "期望上升"}},
                    "why": "1 层子问题无引用 ⇒ 研究层优先补证"})
    if _l1.get("duty") is not None and float(_l1.get("duty")) < 0.35:
        out.append({"kind": "schedule",
                    "cond": {"issue": "layer1_duty_short"},
                    "action": {"key": "rounds_delta", "layer": "1",
                               "delta": 1},
                    "readings": {"before": {"duty_S": _l1.get("duty")},
                                 "after": {"duty_S": "期望上升"}},
                    "why": "1 层职责不足 ⇒ 研究层多一圈逼近"})
    if _l1.get("flags"):
        out.append({"kind": "guard",
                    "cond": {"issue": "layer1_adjudication_noise"},
                    "action": {"key": "thinking_hint",
                               "stages": ["assess_decidability",
                                          "adjudicate_sub_tristate"],
                               "value": "enabled"},
                    "readings": {"before": {"flags": _l1.get("flags")[:6]},
                                 "after": {"flags": "期望下降"}},
                    "why": "1 层裁决/可判定噪声 ⇒ 加深该环节思考"})
    # ── 质量闭环 / 成本 / 证据 / claim gaps / EML 效果信号 → 候选 ──
    _q = s.get("quality") or {}
    if _q.get("answer_ready") is False or _q.get("process_ready") is False:
        out.append({"kind": "guard",
                    "cond": {"issue": "answer_not_ready"},
                    "action": {"key": "thinking_hint",
                               "stages": ["self_check", "manifest"],
                               "value": "enabled"},
                    "readings": {"before": {"answer_ready": _q.get("answer_ready"),
                                            "process_ready": _q.get("process_ready")},
                                 "after": {"answer_ready": "期望 true"}},
                    "why": "答案未就绪或过程合同未达标 ⇒ 加深自检/清单"})
    if _q.get("tri_ratio") is not None and float(_q.get("tri_ratio")) < 0.33:
        out.append({"kind": "probe",
                    "cond": {"issue": "tri_ratio_unstable_quality"},
                    "action": {"key": "thinking_hint",
                               "stages": ["adjudicate_sub_tristate",
                                          "assess_decidability"],
                               "value": "enabled"},
                    "readings": {"before": {"tri_ratio": _q.get("tri_ratio")},
                                 "after": {"tri_ratio": "期望上升"}},
                    "why": "质量三态一致率低 ⇒ 加深裁决/可判定思考"})
    _ag = _q.get("answer_gates") or {}
    if _ag.get("verdict") in ("block", "caveat") or _ag.get("relevance") == "fail":
        out.append({"kind": "guard",
                    "cond": {"issue": "answer_gate_caveat",
                             "verdict": _ag.get("verdict")},
                    "action": {"key": "thinking_hint",
                               "stages": ["self_check", "manifest"],
                               "value": "enabled"},
                    "readings": {"before": {"answer_gate": _ag.get("verdict"),
                                            "relevance": _ag.get("relevance")},
                                 "after": {"answer_gate": "期望 ok"}},
                    "why": "答案门控提示相关不足/需保留 ⇒ 下一跑先补自检"})
    _bud = s.get("budget") or {}
    if _bud.get("hard_hit"):
        out.append({"kind": "guard",
                    "cond": {"issue": "budget_hard_hit"},
                    "action": {"key": "note_cost_no_gain",
                               "tokens": _bud.get("used_tokens")},
                    "readings": {"before": {"hard_hit": True,
                                            "used_tokens": _bud.get("used_tokens")},
                                 "after": {"hard_hit": "期望 false"}},
                    "why": "token 预算硬停 ⇒ 下一跑降圈/降本，避免半程样本"})
    _cg = s.get("claim_gaps") or {}
    if int(_cg.get("unresolved") or 0) > 0:
        out.append({"kind": "probe",
                    "cond": {"issue": "claim_gaps_unresolved"},
                    "action": {"key": "thinking_hint",
                               "stages": ["decompose_normal",
                                          "assess_decidability"],
                               "value": "enabled"},
                    "readings": {"before": {"unresolved": _cg.get("unresolved")},
                                 "after": {"unresolved": "期望下降"}},
                    "why": "存在未解决 claim gaps ⇒ 下一跑先补分解/可判定"})
    _ev = s.get("evidence") or {}
    if int(_ev.get("conflicted") or 0) > 0:
        out.append({"kind": "guard",
                    "cond": {"issue": "external_evidence_conflict"},
                    "action": {"key": "web_hint",
                               "stages": ["research_evidence", "duel_arbitration"],
                               "value": True},
                    "readings": {"before": {"conflicted": _ev.get("conflicted")},
                                 "after": {"conflicted": "期望下降"}},
                    "why": "外部锚点与主张冲突 ⇒ 下一跑优先补证据/仲裁"})
    _pr = s.get("probes") or {}
    if int(_pr.get("probe_skipped") or 0) > 0 or _pr.get("probe_flags"):
        out.append({"kind": "guard",
                    "cond": {"issue": "probe_unobserved"},
                    "action": {"key": "thinking_hint",
                               "stages": ["self_check", "phase_probe"],
                               "value": "enabled"},
                    "readings": {"before": {"probe_skipped": _pr.get("probe_skipped"),
                                            "probe_flags": _pr.get("probe_flags")},
                                 "after": {"probe": "期望有读数"}},
                    "why": "探针被跳过/有探针 flag ⇒ 下一跑先把过程读数补齐"})
    # 道审 → EML 候选（只使用已支持动作键）
    out.extend(dao_candidates(packed))
    try:
        from .frontier_feedback import rank_candidates
        out = rank_candidates(out)
    except Exception:
        pass
    for c in out:
        c["evidence"] = [rid] if rid else []
        _issue = str((c.get("cond") or {}).get("issue") or "")
        c["source"] = "engine/dao" if _issue.startswith("dao_") else "engine/both-all"
    return out


__all__ = ["collect_feedback", "candidates"]
