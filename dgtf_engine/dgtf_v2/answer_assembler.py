# -*- coding: utf-8 -*-
"""输出装配器 v1：把过程层材料重装为可读答案，不新增云调用。

原则：
- 不伪造结论/引用；
- 优先保留过程论证链，而不是只取 answer_summary；
- 明确标注不确定性；
- 失败由调用方回退旧输出。
"""
from __future__ import annotations
from typing import Any

LAYERS = (("0", "0 修行层"), ("1", "1 研究层"),
          ("both", "both 对撞层"), ("all", "all 元层"))


def _d(v):
    return v if isinstance(v, dict) else {}


def _s(v, limit=0):
    t = "" if v is None else str(v)
    return (t[:limit] + "…") if limit and len(t) > limit else t


def _existing_answer(pack: dict) -> str:
    for key in ("answer_summary", "standalone_answer", "answer"):
        v = pack.get(key)
        if isinstance(v, dict):
            v = v.get("answer") or v.get("content") or v.get("text")
        if str(v or "").strip():
            return str(v).strip()
    return ""


def _layer_texts(pack: dict) -> dict[str, str]:
    out = {}
    views = _d(pack.get("views"))
    dt = _d(pack.get("decision_trace"))
    layers = _d(dt.get("layers"))
    for k, _label in LAYERS:
        v = views.get(k)
        t = str(v.get("manifest") or "") if isinstance(v, dict) else ""
        if not t:
            t = str(_d(layers.get(k)).get("product") or "")
        out[k] = t.strip()
    return out


def _evidence(pack: dict) -> list[str]:
    ev = []
    ret = _d(pack.get("retrieval"))
    for u in ret.get("urls") or []:
        if str(u).strip():
            ev.append(str(u).strip())
    for _k, pool in _d(pack.get("pools")).items():
        if not isinstance(pool, dict):
            continue
        for sq in pool.get("sub_questions") or []:
            if not isinstance(sq, dict):
                continue
            for key in ("evidence", "source", "url"):
                if str(sq.get(key) or "").strip():
                    ev.append(_s(sq.get(key), 200))
    # 去重保序
    seen, out = set(), []
    for x in ev:
        if x not in seen:
            seen.add(x); out.append(x)
    return out[:20]


def _subq_support(pack: dict, process: str) -> list[dict]:
    """为每个子问题找过程里最相关的段落；找不到就明确标未覆盖。"""
    paras = [x.strip() for x in process.split("\n\n") if len(x.strip()) > 30]
    rows = []
    idx = 0
    for _k, pool in _d(pack.get("pools")).items():
        if not isinstance(pool, dict):
            continue
        for sq in pool.get("sub_questions") or []:
            if not isinstance(sq, dict):
                continue
            idx += 1
            q = str(sq.get("question") or "")
            keys = {q[i:i+2] for i in range(0, min(24, len(q)), 2) if q[i:i+2].strip()}
            best, score = "", 0
            for para in paras:
                sc = sum(1 for k in keys if k in para)
                if sc > score:
                    best, score = para, sc
            if best and score >= 1:
                rows.append({"idx": idx, "question": q, "covered": True,
                             "support": _s(best, 500), "score": score})
            else:
                rows.append({"idx": idx, "question": q, "covered": False,
                             "support": "", "score": 0})
    return rows

def assemble(pack: dict) -> dict[str, Any]:
    p = _d(pack)
    q = _s(p.get("question") or "", 500)
    texts = _layer_texts(p)
    process_chars = sum(len(x) for x in texts.values())
    process_text = "\n\n".join(texts.values())
    sub_support = _subq_support(p, process_text)
    existing = _existing_answer(p)
    # 结论：优先已有非空答案；否则选信息量最大的层开头
    direct = existing
    if not direct:
        best = max(texts, key=lambda k: len(texts.get(k) or ""), default="")
        direct = _s(texts.get(best), 1200)
    # 论证链：保留每层摘要，不只保留结论
    args = []
    for k, label in LAYERS:
        t = texts.get(k) or ""
        if t:
            args.append("### %s\n%s" % (label, _s(t, 1200)))
    evidence = _evidence(p)
    both = _d(p.get("both_argument"))
    graph = _d(both.get("argument_graph"))
    unc = []
    for x in graph.get("defeated") or []:
        unc.append("败方：" + _s(x, 200))
    for x in graph.get("undecided") or []:
        unc.append("悬置：" + _s(x, 200))
    qa = _d(p.get("quality"))
    if qa.get("answer_ready_reason"):
        unc.append("未 ready：" + _s(qa.get("answer_ready_reason"), 300))
    ac = _d(p.get("all_closure"))
    for x in ac.get("residual_risks") or []:
        unc.append("风险：" + _s(x, 200))
    actions = [_s(x, 300) for x in (ac.get("actions") or []) if str(x).strip()]
    parts = ["## 结论", "", direct or "（未形成可读结论）", ""]
    if args:
        parts += ["## 论证链", ""] + ["\n\n".join(args), ""]
    if sub_support:
        parts += ["## 子问题回应", ""]
        for x in sub_support:
            if x["covered"]:
                parts.append("- 子问题%d：%s" % (x["idx"], x["support"]))
            else:
                parts.append("- 子问题%d：未覆盖（需补证据）" % x["idx"])
        parts += [""]
    if evidence:
        parts += ["## 证据与来源", ""] + ["- " + x for x in evidence] + [""]
    if unc:
        parts += ["## 不确定性与未决", ""] + ["- " + x for x in unc] + [""]
    if actions:
        parts += ["## 可执行动作", ""] + ["- " + x for x in actions] + [""]
    text = "\n".join(parts).strip()
    audit = {"schema": "dgtf.assembly_audit.v1",
             "process_chars": process_chars,
             "assembled_chars": len(text),
             "existing_answer_chars": len(existing),
             "layers_used": [k for k in texts if texts.get(k)],
             "evidence_n": len(evidence),
             "uncertainty_n": len(unc),
             "actions_n": len(actions),
             "subq_total": len(sub_support),
             "subq_covered": sum(1 for x in sub_support if x["covered"]),
             "source": "views/layers + contracts + pools",
             "note": "抽取式装配；未改写事实，证据原文保留"}
    return {"answer": text, "direct_answer": direct,
            "argument_chain": args, "evidence": evidence,
            "uncertainty": unc, "actions": actions,
            "subquestion_responses": sub_support, "assembly_audit": audit}
