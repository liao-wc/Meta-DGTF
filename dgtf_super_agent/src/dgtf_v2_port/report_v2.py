# -*- coding: utf-8 -*-
"""Meta-DGTF v2 产物报告模板：结论先行、分层清晰、追溯明确。"""
from __future__ import annotations


def _s(v, limit=0):
    t = "" if v is None else str(v)
    return (t[:limit] + "…") if limit and len(t) > limit else t


def _d(v):
    return v if isinstance(v, dict) else {}


def _l(v):
    return v if isinstance(v, list) else []


def _text(v, limit=0):
    if isinstance(v, dict):
        for k in ("answer", "content", "text", "summary", "decision", "result"):
            if str(v.get(k) or "").strip():
                return _text(v.get(k), limit)
        return ""
    t = _s(v)
    if t.startswith("{") and "'" in t:
        return ""
    return _s(t, limit)


def _bullets(items, empty="无"):
    rows = [x for x in (items or []) if str(x).strip()]
    return "\n".join("- " + _s(x, 300) for x in rows) if rows else "- " + empty


def render_report_v2(result: dict) -> str:
    r = _d(result)
    q = _s(r.get("question") or "未命名问题")
    sd = _d(r.get("solve_decision"))
    qa = _d(r.get("quality"))
    op = _d(r.get("oracle_panel"))
    sg = _d(op.get("subgoal"))
    pv = _d(r.get("provenance"))
    ls = _d(r.get("layer_scheduler"))
    dt = _d(r.get("decision_trace"))
    ac = _d(r.get("all_closure"))
    both = _d(r.get("both_argument"))
    one = _d(r.get("one_contract"))
    zero = _d(r.get("zero_contract"))
    views = _d(r.get("views"))
    rid = _s(r.get("id") or "")
    conclusion = (_text(r.get("answer"), 1200) or
                  _text(r.get("answer_summary"), 1200) or
                  _text(r.get("standalone_answer"), 1200) or
                  _text(ac.get("decision"), 1200) or
                  "本次运行未形成可读结论")
    # [输出质量] 明确要求“只给最终数字/答案”的题：结论只保留最终答案；
    # 原文仍在 packed/answer_full 中可追溯，不生成新事实。
    try:
        from dgtf_super_agent.src.dgtf_v2_port.answer_directness import extract as _ad_report
        _ad_r = _ad_report(q, conclusion)
        if _ad_r.get("applied"):
            conclusion = str(_ad_r.get("direct_answer") or conclusion)
    except Exception:
        pass
    nav = ["0 一页摘要", "1 运行档案", "2 路线与停止决策", "3 四层发现",
           "4 张力与未决", "5 落地", "6 质量与审计", "7 追溯"]
    out = [f"# Meta-DGTF · {q}", "",
           "> **v2 产物报告** · 结论先行 · 细节后置",
           ">", "> " + " → ".join(nav), ""]
    out += ["## 0. 一页摘要", "",
            "| 项目 | 值 |", "|---|---|",
            f"| 问题 | {_s(q, 160)} |",
            f"| 结论 | {_s(conclusion, 500).replace('|', '/')} |",
            f"| 停止 | stop={sd.get('stop')}；action={_s(sd.get('action'))}；paused={sd.get('paused')} |",
            f"| 收敛 | solve={sd.get('solve_stop')}；converge={sd.get('converge_stop')}；契约覆盖={sd.get('answer_contract_coverage')} |",
            f"| 质量 | {qa.get('answer_quality')} / ready={qa.get('answer_ready')} |",
            f"| 路线 | {r.get('route')}；已执行 {ls.get('executed_layers')} |",
            f"| 选择器 | {op.get('selector') or '-'}；need={sg.get('need') or '-'}；family={sg.get('route_family') or '-'} |",
            f"| 决策 | action={op.get('action') or '-'}；policy={op.get('policy') or '-'}；path={op.get('path') or '-'} |",
            f"| 探针 | n={(op.get('probe') or {}).get('n')}；refreshed={(op.get('probe') or {}).get('refreshed')}；applied={op.get('probe_applied')} |",
            f"| 输出模式 | {r.get('output_mode') or '-'}；replace={_d(r.get('output_dispatch')).get('replace_v2')} |",
            f"| 外部验证 | {_d(r.get('external_validation')).get('status') or '-'}；authority={_d(r.get('external_validation')).get('authority') or '-'}；human_required={_d(r.get('external_validation')).get('human_signoff_required')} |",
            ""]
    out += ["## 1. 运行档案", "", "| 字段 | 值 |", "|---|---|",
            f"| run_id | {_s(rid or op.get('run_id') or '-')} |",
            f"| 启动路线 | {r.get('route')} |",
            f"| 已执行层 | {ls.get('executed_layers')} |",
            f"| 预算 | tokens={r.get('llm_tokens')}；calls={r.get('llm_calls')} |",
            f"| 引擎 | {pv.get('engine_version') or '-'} |",
            f"| 提交 | {pv.get('git_sha') or '-'} |",
            f"| 旧版全文 | 同名 .legacy.md |",
            f"| 全量字段 | 同名 .packed.json |", ""]
    out += ["## 2. 路线与停止决策", "",
            f"- 为什么走这条路线：选择器 {op.get('selector') or '-'} 依据 need={sg.get('need') or '-'}，进入 family={sg.get('route_family') or '-'}。",
            f"- 为什么停/不停：stop={sd.get('stop')}；action={sd.get('action')}；paused={sd.get('paused')}；budget_hit={sd.get('budget_hit')}。",
            f"- 停止理由：{_s(sd.get('reason') or '未记录', 500)}",
            f"- 说明：{_s(sd.get('note') or '到终点不是硬停；只有解决或收敛才停。', 300)}", ""]
    out += ["## 3. 四层发现", ""]
    for layer, label in (("0", "0 修行层"), ("1", "1 研究层"),
                         ("both", "both 对撞层"), ("all", "all 元层")):
        row = _d(_d(dt.get("layers")).get(layer))
        view = _d(views.get(layer))
        product = _s(view.get("manifest") or row.get("product") or "", 700)
        entered = row.get("entered") or bool(view)
        if not entered:
            continue
        idx = ("0", "1", "both", "all").index(layer) + 1
        out += [f"### 3.{idx} {label}", "",
                f"- 进入：{entered}；圈数：{row.get('rounds')}；停止：{_s(row.get('stop') or view.get('stop_reason') or '未记录', 200)}",
                "", "**发现摘要**", "", product or "（无摘要，详见 legacy/packed）", ""]
    graph = _d(both.get("argument_graph"))
    ah = _d(r.get("answer_hierarchy"))
    if ah:
        out += ["## 3.5 分层答案与过程轨迹", ""]
        for lk in ("0", "1", "both", "all"):
            la = _d(_d(ah.get("sublayers")).get(lk))
            if la:
                out += [f"- 子层 {lk}：{_s(la.get('status'))}；快照答案 {len(_s(la.get('answer')))} 字；"
                        f"候选/线头/悬置={_d(la.get('counts'))}"]
        ra = _d(ah.get("route_answer"))
        if ra:
            out += [f"- 路线答案：{_s(ra.get('status'))}；route={ra.get('route')}；"
                    f"source={_s(ra.get('answer_source'))}"]
        ca = _d(ah.get("convergence_answer"))
        if ca:
            out += [f"- 收敛答案：{_s(ca.get('status'))}；ready={ca.get('answer_ready')}"]
        sa = _d(ah.get("stop_answer"))
        if sa:
            out += [f"- 停止答案：{_s(sa.get('status'))}；source={_s(sa.get('answer_source'))}"]
        out += [f"- 过程轨迹：{ah.get('trace_n')} 条", ""]
    out += ["## 4. 张力与未决", "", "### 4.1 对撞保留", "",
            _bullets(_l(graph.get("defeated")), "无败方记录"), "",
            "**悬置**", "", _bullets(_l(graph.get("undecided")), "无悬置记录"), "",
            "### 4.2 停止时未决", "",
            _bullets(_l(_d(r.get("deferred_stop_audit")).get("items")), "无未决记录"), ""]
    out += ["## 5. 落地", "", "### 5.1 决议", "", _s(ac.get("decision") or "未记录", 1000), "",
            "### 5.2 动作", "", _bullets(_l(ac.get("actions")), "无动作"), "",
            "### 5.3 风险", "", _bullets(_l(ac.get("residual_risks")), "无风险记录"), "",
            "### 5.4 不做/边界", "", _bullets(_l(ac.get("not_do")), "无边界记录"), ""]
    out += ["## 6. 质量与审计", "", "| 项 | 值 |", "|---|---|",
            f"| answer_quality | {qa.get('answer_quality')} |",
            f"| answer_ready | {qa.get('answer_ready')} |",
            f"| ready 原因 | {_s(qa.get('answer_ready_reason') or '无', 300)} |",
            f"| 0 契约 | ok={_d(zero).get('ok')} |",
            f"| 1 契约 | ok={_d(one).get('ok')}；no_actions={_d(one).get('no_actions')} |",
            f"| both 契约 | ok={_d(both).get('ok')}；合成={bool(graph.get('synthesis'))} |",
            f"| all 契约 | ok={ac.get('ok')}；decision={bool(ac.get('decision'))} |",
            f"| provenance | engine={pv.get('engine_file') or '-'}；git={pv.get('git_sha') or '-'} |", ""]
    sched = _d(r.get("output_schedule"))
    if sched and (sched.get("evidence") or sched.get("uncertainty") or sched.get("actions")):
        out += ["## 8. 调度补充（不替换主答案）", ""]
        if sched.get("evidence"):
            out += ["**证据**", ""] + ["- " + _s(x, 300) for x in sched["evidence"]] + [""]
        if sched.get("uncertainty"):
            out += ["**不确定性**", ""] + ["- " + _s(x, 300) for x in sched["uncertainty"]] + [""]
        if sched.get("actions"):
            out += ["**动作**", ""] + ["- " + _s(x, 300) for x in sched["actions"]] + [""]
    out += ["## 7. 追溯", "",
            "- 本报告由 v2 模板从同一次运行结果渲染。",
            "- 人类可读：本文件；旧版渲染：同名 .legacy.md；全量结构化：同名 .packed.json。",
            "- 权威依据是 packed 与门禁检查，不是本 md 文本。",
            f"- run_id：{rid or '-'}；packed 入口：同名 .packed.json。", ""]
    return "\n".join(out)
