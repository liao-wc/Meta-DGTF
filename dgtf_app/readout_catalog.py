# -*- coding: utf-8 -*-
"""App 统一读数台：把 packed 中可展示/可追溯的数据分类映射。

设计：
- 只读 packed，不改产物；
- 每项标明来源，避免“读数脱离证据”；
- 空值不伪造，显示为 —；
- 读数是投影，不是道本身。
"""
from __future__ import annotations

SCHEMA = "dgtf.readout.v1"


def _d(v):
    return v if isinstance(v, dict) else {}


def _l(v):
    return v if isinstance(v, list) else []


def _s(v, n=240):
    if v is None:
        return "—"
    if isinstance(v, bool):
        return "是" if v else "否"
    if isinstance(v, (dict, list)):
        try:
            import json
            t = json.dumps(v, ensure_ascii=False, default=str)
        except Exception:  # noqa: BLE001
            t = str(v)
    else:
        t = str(v)
    t = t.strip()
    if not t:
        return "—"
    return t if len(t) <= n else t[:n - 1] + "…"


def _item(key, label, value, source):
    return {"key": str(key), "label": str(label),
            "value": _s(value), "source": str(source)}


def _cat(cid, title, items, source):
    items = [x for x in items if x]
    return {"id": cid, "title": title, "source": source,
            "items": items} if items else None


def build_readout(packed: dict | None) -> dict:
    p = _d(packed)
    dt = _d(p.get("decision_trace"))
    q = _d(p.get("quality"))
    pl = _d(p.get("process_ledger"))
    ls = _d(p.get("layer_scheduler"))
    g = _d(ls.get("goal"))
    tr = _l(ls.get("trace"))
    aud = _d(p.get("decidability_audit"))
    both = _d(p.get("both_argument"))
    allc = _d(p.get("all_closure"))
    zc = _d(p.get("zero_contract"))
    oc = _d(p.get("one_contract"))
    onto = _d(p.get("dgtf_ontology"))
    try:
        from dgtf_v2.ontology import build_report as _onto_build
        _orep = _onto_build(p)
    except Exception:  # noqa: BLE001
        _orep = {}
    if not onto and isinstance(_orep, dict) and _orep:
        onto = _orep
    provenance = _d(p.get("provenance"))

    route_items = [
        _item("policy", "入口 policy", ls.get("entry_policy"),
              "layer_scheduler.entry_policy"),
        _item("dialectic_entry", "dialectic 入口", ls.get("dialectic_entry"),
              "layer_scheduler.dialectic_entry"),
        _item("start_end", "起点→终点",
              (str(g.get("start") or "?") + "→" + str(g.get("end") or "?")),
              "layer_scheduler.goal"),
        _item("traversed", "实际经过", "→".join(_l(g.get("traversed"))),
              "layer_scheduler.goal.traversed"),
        _item("executed", "实际执行", "→".join(_l(ls.get("executed_layers"))),
              "layer_scheduler.executed_layers"),
        _item("start_completed", "入口前缀完成", g.get("start_completed"),
              "layer_scheduler.goal.start_completed"),
        _item("reached_end", "到达终点", g.get("reached_end"),
              "layer_scheduler.goal.reached_end"),
    ]
    added = [r.get("layer") for r in tr
             if isinstance(r, dict) and r.get("action") == "add"]
    if added:
        route_items.append(_item("added", "状态增加层", "、".join(map(str, added)),
                                 "layer_scheduler.trace.add"))
    pol_jumps = [str(r.get("from") or "?") + "→" + str(r.get("to") or "?")
                 for r in tr if isinstance(r, dict)
                 and r.get("action") == "jump_policy"]
    if pol_jumps:
        route_items.append(_item("policy_jumps", "policy 跳转",
                                 "；".join(pol_jumps), "layer_scheduler.trace.jump_policy"))
    ent_jumps = [str(r.get("from") or "?") + "⇄" + str(r.get("to") or "?")
                 for r in tr if isinstance(r, dict)
                 and r.get("action") == "jump_entry_variant"]
    if ent_jumps:
        route_items.append(_item("entry_jumps", "入口切换", "；".join(ent_jumps),
                                 "layer_scheduler.trace.jump_entry_variant"))
    pushes = [r for r in tr if isinstance(r, dict)
              and r.get("action") == "policy_frame_push"]
    rets = [r for r in tr if isinstance(r, dict)
            and r.get("action") == "policy_frame_return"]
    depth = max([int(r.get("depth") or 0) for r in pushes + rets] or [0])
    route_items.append(_item("policy_frames", "policy 帧 push/return/深度",
                             "%d/%d/%d" % (len(pushes), len(rets), depth),
                             "layer_scheduler.trace.policy_frame_*"))
    visits = [r for r in tr if isinstance(r, dict)
              and r.get("action") == "visit_contract"]
    if visits:
        _vs = []
        for _r in visits[:8]:
            _vs.append("%s:%s(%s圈)" % (_r.get("layer"),
                                       str(_r.get("subgoal") or "")[:24],
                                       _r.get("max_rounds")))
        route_items.append(_item("visit_contracts", "访问契约（层:小目标/圈数）",
                                 "；".join(_vs),
                                 "layer_scheduler.trace.visit_contract"))
    _sd = p.get("solve_decision") if isinstance(p, dict) else {}
    if isinstance(_sd, dict) and _sd.get("schema"):
        route_items.append(_item(
            "solve_stop", "停止/检查点",
            ("停止：" if _sd.get("stop") else "不停：") + str(_sd.get("reason") or ""),
            "solve_decision"))
    _rc = p.get("route_contract_audit") if isinstance(p, dict) else {}
    if isinstance(_rc, dict) and _rc.get("schema"):
        route_items.append(_item(
            "route_contract", "固定入口/起点/终点",
            "%s；%s%s" % ("通过" if _rc.get("ok") else "失败",
                           "、".join(map(str, _rc.get("violations") or [])) or "中间任意跳",
                           ("；终点后泄漏：" + "、".join(map(str, _rc.get("post_end_layers") or [])))
                           if _rc.get("post_end_layers") else ""),
            "route_contract_audit"))
    _th = p.get("thesis_audit") if isinstance(p, dict) else {}
    if isinstance(_th, dict) and _th.get("schema"):
        route_items.append(_item(
            "thesis_convergence", "整体命题收敛",
            "%s；%s" % (_th.get("coverage"),
                         "已收敛" if _th.get("converged") else
                         "缺失：" + "、".join(map(str, _th.get("missing") or []))),
            "thesis_audit"))
    _rep = p.get("route_answer_repair") if isinstance(p, dict) else {}
    if isinstance(_rep, dict) and _rep.get("schema"):
        route_items.append(_item(
            "answer_repair", "回答契约修复",
            "%s→%s；缺项 %s→%s" % (
                _rep.get("coverage_before"), _rep.get("coverage_after"),
                "、".join(map(str, _rep.get("missing_before") or [])) or "无",
                "、".join(map(str, _rep.get("missing_after") or [])) or "无"),
            "route_answer_repair"))
    _aa = p.get("route_answer_audit") if isinstance(p, dict) else {}
    if isinstance(_aa, dict) and _aa.get("schema"):
        _cov = _aa.get("coverage")
        _miss = _aa.get("missing") or []
        route_items.append(_item(
            "answer_contract", "路线回答契约覆盖",
            (("%s" % _cov) if _cov is not None else "?") +
            ("；缺失：" + "、".join(map(str, _miss)) if _miss else "；无缺失"),
            "route_answer_audit"))

    _op = p.get("oracle_panel") if isinstance(p, dict) else {}
    if isinstance(_op, dict) and _op.get("selector"):
        _sg = _op.get("subgoal") or {}
        route_items.append(_item(
            "oracle_panel", "oracle 选择器/子目标",
            "%s；need=%s；family=%s；action=%s；policy=%s；probe=%s/%s；stop=%s" % (
                _op.get("selector"), _sg.get("need"),
                _sg.get("route_family"), _op.get("action"),
                _op.get("policy"),
                ((_op.get("probe") or {}).get("n")),
                ((_op.get("probe") or {}).get("refreshed")),
                _op.get("solve_stop")),
            "oracle_panel"))

    _ev = p.get("external_validation") if isinstance(p, dict) else {}
    if isinstance(_ev, dict) and _ev.get("status"):
        route_items.append(_item("external_validation", "外部验证（自动）",
                                 "%s / %s" % (_ev.get("status"), _ev.get("authority")),
                                 "external_validation"))
    _om = p.get("output_mode") if isinstance(p, dict) else None
    if _om:
        route_items.append(_item("output_mode", "输出模式", str(_om), "output_mode"))
    _sched = p.get("output_schedule") if isinstance(p, dict) else {}
    if isinstance(_sched, dict) and _sched.get("audit"):
        _ev = len(_sched.get("evidence") or [])
        _un = len(_sched.get("uncertainty") or [])
        _ac = len(_sched.get("actions") or [])
        route_items.append(_item(
            "output_schedule", "调度补充（不替换主答案）",
            "证据%d / 不确定性%d / 动作%d" % (_ev, _un, _ac),
            "output_schedule"))

    process_items = []
    if pl:
        process_items += [
            _item("standard_all", "四层标准", pl.get("standard_all"),
                  "process_ledger.standard_all"),
        ]
        layers = _d(pl.get("layers"))
        for k in ("0", "1", "both", "all"):
            v = _d(layers.get(k))
            if v:
                process_items.append(_item(
                    "layer_" + k, k + " 层",
                    "圈=%s 标准=%s 事实=%s" % (
                        v.get("rounds"), "✅" if v.get("standard_ok") else "⚠",
                        "✅" if v.get("fact_ok") else "⚠"),
                    "process_ledger.layers." + k))
    quality_items = [
        _item("answer_ready", "答案就绪", q.get("answer_ready"),
              "quality.answer_ready"),
        _item("answer_quality", "答案质量", q.get("answer_quality"),
              "quality.answer_quality"),
        _item("ready_reason", "就绪/降级原因", q.get("answer_ready_reason"),
              "quality.answer_ready_reason"),
        _item("coverage", "覆盖", q.get("coverage"), "quality.coverage"),
        _item("verified", "验证", q.get("verified"), "quality.verified"),
    ]
    tension_items = [
        _item("threads", "both 线头", len(_l(both.get("threads"))),
              "both_argument.threads"),
        _item("suspensions", "悬置", len(_l(both.get("suspensions"))),
              "both_argument.suspensions"),
        _item("adjudications", "裁决", len(_l(both.get("adjudications"))),
              "both_argument.adjudications"),
        _item("residual", "残余风险", len(_l(allc.get("residual_risks"))),
              "all_closure.residual_risks"),
    ]
    zero_items = [
        _item("zero_contract", "0 层契约", zc.get("ok"), "zero_contract.ok"),
        _item("one_contract", "1 层契约", oc.get("ok"), "one_contract.ok"),
        _item("decidability", "可判定性审计",
              str(aud.get("status") or "未测") + "/bad=" + str(aud.get("bad") or 0),
              "decidability_audit"),
        _item("unverified", "未证项", len(_l(aud.get("bad_items"))),
              "decidability_audit.bad_items"),
    ]
    cost_items = [
        _item("tokens", "LLM tokens", p.get("llm_tokens"), "llm_tokens"),
        _item("calls", "LLM calls", p.get("llm_calls"), "llm_calls"),
        _item("wall", "墙钟秒", p.get("wall_seconds") or p.get("elapsed_seconds"),
              "wall_seconds"),
        _item("web", "联网检索", p.get("web_queries") or p.get("search_calls"),
              "web_queries"),
    ]
    prov_items = [
        _item("engine", "引擎", p.get("engine_version") or p.get("version"),
              "engine_version"),
        _item("model", "模型", p.get("model") or provenance.get("model"),
              "model"),
        _item("question", "问题", p.get("question"), "question"),
        _item("qtype", "题型", dt.get("question_type") or q.get("qtype"),
              "decision_trace.question_type"),
        _item("commit", "提交", provenance.get("commit") or provenance.get("git"),
              "provenance"),
    ]
    dgtf_items = []
    if _orep:
        z = _d(_orep.get("zero"))
        t = _d(_orep.get("tension"))
        ig = _d(_orep.get("integration"))
        ge = _d(_orep.get("generativity"))
        fa = _d(_orep.get("falsifiability"))
        dgtf_items = [
            _item("zero_kind", "0 的分类",
                  "、".join(_l(z.get("categories"))) or "—",
                  "ontology.zero.categories"),
            _item("zero_integrity", "0 完整度（shadow）",
                  z.get("integrity_ratio"), "ontology.zero.integrity_ratio"),
            _item("tension_kept", "未消解张力",
                  t.get("unresolved_kept"), "ontology.tension.unresolved_kept"),
            _item("tension_ratio", "张力保持率（shadow）",
                  t.get("preservation_ratio"),
                  "ontology.tension.preservation_ratio"),
            _item("integration_mode", "整合模式", ig.get("mode"),
                  "ontology.integration.mode"),
            _item("generativity", "生成事件", ge.get("events_total"),
                  "ontology.generativity.events_total"),
            _item("falsifiable", "可证伪条件", fa.get("has_reversal_conditions"),
                  "ontology.falsifiability.has_reversal_conditions"),
            _item("dao", "道审", _d(_orep.get("dao")).get("status"),
                  "ontology.dao"),
        ]
    onto_items = []
    if onto:
        for k in ("traversal", "zero_integrity", "tension_preservation",
                  "integration_gain", "generativity", "falsifiability", "dao_audit"):
            if k in onto:
                onto_items.append(_item(k, k, onto.get(k), "dgtf_ontology." + k))
    if not onto_items:
        onto_items.append(_item("ontology_status", "本体报告", "unavailable",
                                "dgtf_v2.ontology"))
    evidence_items = [
        _item("recall_n", "历史回声", _d(p.get("recall")).get("n"), "recall.n"),
        _item("recall_hits", "回声命中",
              "；".join(str(h.get("run_id")) + "：" + str(h.get("answer"))[:60]
                        for h in _l(_d(p.get("recall")).get("hits"))[:5]),
              "recall.hits"),
        _item("anchor", "外部锚点",
              _d(p.get("external_anchor")).get("status")
              or _d(p.get("external_anchor")).get("path"),
              "external_anchor"),
        _item("knowledge", "知识回声",
              len(_l(_d(p.get("knowledge_echo")).get("hits"))),
              "knowledge_echo.hits"),
        _item("reference", "参考记忆",
              len(_l(_d(p.get("reference_memory")).get("hits"))),
              "reference_memory.hits"),
    ]
    feedback_items = [
        _item("signals", "自反馈信号",
              len(_l(_d(p.get("self_feedback")).get("signals"))),
              "self_feedback.signals"),
        _item("eml_candidates", "EML 候选",
              len(_l(_d(p.get("self_feedback")).get("eml_candidates"))),
              "self_feedback.eml_candidates"),
        _item("llm_feedback", "LLM 反馈",
              len(_l(_d(p.get("self_feedback")).get("llm_feedback"))),
              "self_feedback.llm_feedback"),
        _item("actions", "EML 动作",
              len(_l(p.get("actions"))), "actions"),
    ]
    budget_items = []
    b = _d(p.get("budget"))
    if b:
        for k in ("max_tokens", "used_tokens", "remaining_tokens",
                  "max_minutes", "used_minutes", "stop_reason"):
            if k in b:
                budget_items.append(_item(k, k, b.get(k), "budget." + k))
    diag_items = [
        _item("core_ok", "核心审计", p.get("core_ok"), "core_ok"),
        _item("not_do", "未做清单", len(_l(p.get("not_do"))), "not_do"),
        _item("llm_bad_json", "LLM 坏 JSON", p.get("llm_bad_json"),
              "llm_bad_json"),
        _item("llm_json_repaired", "JSON 修复", p.get("llm_json_repaired"),
              "llm_json_repaired"),
        _item("llm_cb_opened", "熔断打开", p.get("llm_cb_opened"),
              "llm_cb_opened"),
        _item("llm_cb_skipped", "熔断跳过", p.get("llm_cb_skipped"),
              "llm_cb_skipped"),
        _item("input_sanity", "输入 sanity",
              _d(p.get("input_sanity")).get("status")
              or _d(p.get("input_sanity")).get("ok"),
              "input_sanity"),
        _item("anchor_warning", "锚点告警", p.get("_anchor_tier_warning"),
              "_anchor_tier_warning"),
    ]
    _trace_labels = {
        "run": "计划执行", "executed": "执行完成", "add": "状态增层",
        "skip": "跳过", "jump_layer": "跳层", "jump_policy": "跳 policy",
        "jump_entry_variant": "入口切换", "policy_queued": "policy 排队",
        "entry_queued": "入口排队", "policy_frame_push": "policy 帧压入",
        "policy_frame_return": "policy 帧返回",
    }
    timeline_items = []
    for _i, _ev in enumerate(_l(tr)[-24:]):
        if not isinstance(_ev, dict):
            continue
        _act = str(_ev.get("action") or "")
        if _act in ("run", "executed", "add", "skip"):
            _val = str(_ev.get("layer") or "")
            if _act == "executed" and _ev.get("rounds") is not None:
                _val += "（%s 圈）" % _ev.get("rounds")
            if _act in ("add", "skip") and _ev.get("why"):
                _val += "：" + str(_ev.get("why"))[:80]
        elif _act in ("jump_policy", "jump_entry_variant"):
            _val = str(_ev.get("from") or "?") + "→" + str(_ev.get("to") or "?")
        elif _act in ("policy_queued", "entry_queued"):
            _val = "→" + str(_ev.get("to") or "?")
        elif _act in ("policy_frame_push", "policy_frame_return"):
            _val = "policy=" + str(_ev.get("policy") or "?") + " end=" + str(_ev.get("end") or "?") + " depth=" + str(_ev.get("depth") or "?")
        else:
            _val = _s(_ev, 100)
        timeline_items.append(_item(
            "ev_%02d" % _i, _trace_labels.get(_act, _act) or _act,
            _val, "layer_scheduler.trace[%d]" % _i))
    table_items = []
    rt = _d(p.get("readings_table"))
    if rt:
        for k in ("rows", "columns", "summary"):
            if k in rt:
                table_items.append(_item(k, k, rt.get(k), "readings_table." + k))
    # 分层答案 / 过程轨迹：只在新版产物存在时单独成卡，旧产物不改变 14 类口径。
    hierarchy_items = []
    _ah = _d(p.get("answer_hierarchy"))
    if _ah:
        for _layer, _la in (_d(_ah.get("sublayers"))).items():
            _la = _d(_la)
            hierarchy_items.append(_item(
                "layer_" + str(_layer), "子层 " + str(_layer) + " 答案",
                "status=%s；len=%s；counts=%s" % (
                    _la.get("status"), len(_s(_la.get("answer"))),
                    _d(_la.get("counts"))), "answer_hierarchy.sublayers." + str(_layer)))
        _ra = _d(_ah.get("route_answer"))
        if _ra:
            hierarchy_items.append(_item("route_answer", "最终路线答案",
                "status=%s；route=%s；source=%s" % (_ra.get("status"), _ra.get("route"), _ra.get("answer_source")),
                "answer_hierarchy.route_answer"))
        _ca = _d(_ah.get("convergence_answer"))
        if _ca:
            hierarchy_items.append(_item("convergence_answer", "最终收敛答案",
                "status=%s；ready=%s" % (_ca.get("status"), _ca.get("answer_ready")),
                "answer_hierarchy.convergence_answer"))
        _sa = _d(_ah.get("stop_answer"))
        if _sa:
            hierarchy_items.append(_item("stop_answer", "停止点答案",
                "status=%s；source=%s" % (_sa.get("status"), _sa.get("answer_source")),
                "answer_hierarchy.stop_answer"))
        hierarchy_items.append(_item("subgoal_signal", "子目标信号",
                                     _ah.get("subgoal_signal") or "missing",
                                     "answer_hierarchy.subgoal_signal"))
        hierarchy_items.append(_item("trace_n", "过程轨迹事件数", _ah.get("trace_n"),
                                     "answer_hierarchy.trace_n"))
    cats = [
        _cat("route", "路线 / 跳转 / 帧", route_items, "layer_scheduler"),
        _cat("process", "四层过程账本", process_items, "process_ledger"),
        _cat("quality", "答案与质量", quality_items, "quality"),
        _cat("tension", "张力 / 悬置 / 裁决", tension_items, "both/all"),
        _cat("zero", "0 的留白与可判定", zero_items, "contracts/audit"),
        _cat("cost", "成本 / 墙钟", cost_items, "packed"),
        _cat("provenance", "溯源", prov_items, "provenance"),
        _cat("evidence", "证据 / 回声 / 锚点", evidence_items, "recall/echo/anchor"),
        _cat("feedback", "自反馈 / EML", feedback_items, "self_feedback/actions"),
        _cat("budget", "预算读数", budget_items, "budget"),
        _cat("timeline", "事件时间线", timeline_items, "layer_scheduler.trace"),
        _cat("hierarchy", "分层答案 / 过程轨迹", hierarchy_items, "answer_hierarchy"),
        _cat("diagnostics", "诊断 / 失败 / 告警", diag_items, "packed.diagnostics"),
        _cat("readings", "读数总表", table_items, "readings_table"),
        _cat("dgtf", "DGTF 本体读数（负能力）", dgtf_items, "dgtf_v2.ontology"),
        _cat("ontology", "DGTF 本体读数", onto_items, "dgtf_ontology"),
    ]
    cats = [c for c in cats if c]
    return {"schema": SCHEMA, "ok": bool(p), "n_categories": len(cats),
            "categories": cats,
            "note": "读数是可追溯投影，不是道本身；空值不伪造。"}
