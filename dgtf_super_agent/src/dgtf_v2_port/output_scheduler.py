# -*- coding: utf-8 -*-
"""输出调度层最小实现：collect → select → synthesize → constrain → verify → render。"""
from __future__ import annotations
from typing import Any

LAYERS = ("0", "1", "both", "all")


def _d(v):
    return v if isinstance(v, dict) else {}


def _s(v, limit=0):
    t = "" if v is None else str(v)
    return (t[:limit] + "…") if limit and len(t) > limit else t


def _answer(pack):
    for key in ("answer_summary", "standalone_answer", "answer"):
        v = pack.get(key)
        if isinstance(v, dict):
            v = v.get("answer") or v.get("content") or v.get("text")
        if str(v or "").strip():
            return str(v).strip()
    return ""


def schedule(pack: dict, mode: str = "lean") -> dict[str, Any]:
    p = _d(pack)
    stages = {}
    # collect
    views = _d(p.get("views")); dt = _d(p.get("decision_trace")); layers = _d(dt.get("layers"))
    materials = {}
    for k in LAYERS:
        v = views.get(k)
        t = str(v.get("manifest") or "") if isinstance(v, dict) else ""
        if not t:
            t = str(_d(layers.get(k)).get("product") or "")
        if t.strip():
            materials[k] = t.strip()
    stages["collect"] = {"layers": list(materials), "chars": sum(len(x) for x in materials.values())}
    # select
    current = _answer(p)
    best_layer = max(materials, key=lambda k: len(materials.get(k) or ""), default="")
    primary = current or materials.get(best_layer, "")
    stages["select"] = {"source": "existing_answer" if current else ("layer:" + best_layer if best_layer else "none"),
                        "chars": len(primary)}
    # synthesize (extractive, no fabrication)
    evidence = []
    for u in _d(p.get("retrieval")).get("urls") or []:
        if str(u).strip(): evidence.append(str(u))
    both = _d(p.get("both_argument")); graph = _d(both.get("argument_graph"))
    uncertainty = []
    uncertainty += ["败方：" + _s(x, 200) for x in (graph.get("defeated") or [])]
    uncertainty += ["悬置：" + _s(x, 200) for x in (graph.get("undecided") or [])]
    qa = _d(p.get("quality"))
    if qa.get("answer_ready_reason"):
        uncertainty.append("未 ready：" + _s(qa.get("answer_ready_reason"), 250))
    ac = _d(p.get("all_closure"))
    actions = [_s(x, 250) for x in (ac.get("actions") or []) if str(x).strip()]
    stages["synthesize"] = {"primary_chars": len(primary), "evidence": len(evidence),
                            "uncertainty": len(uncertainty), "actions": len(actions)}
    # constrain
    notes = []
    if not primary: notes.append("无主答案，保留空结论")
    if not evidence: notes.append("无证据，不能标 verified")
    if not uncertainty: notes.append("无显式不确定性")
    stages["constrain"] = {"notes": notes}
    # verify
    kws = set()
    for _, pool in _d(p.get("pools")).items():
        if isinstance(pool, dict):
            for sq in pool.get("sub_questions") or []:
                if isinstance(sq, dict):
                    q = str(sq.get("question") or "")
                    kws.update(q[i:i+2] for i in range(0, min(24, len(q)), 2))
    # lean：有主答案时不再拼全部过程材料；无主答案才回退材料。
    if mode == "lean" and primary:
        material_text = ""
    else:
        material_text = "\n\n".join("### 层%s\n%s" % (k, _s(v, 1500)) for k, v in materials.items())
    text = "\n\n".join([
        "## 结论\n\n" + (primary or "（未形成可读结论）"),
        ("## 论证材料\n\n" + material_text) if material_text else "",
        "## 证据\n\n" + ("\n".join("- " + x for x in evidence) if evidence else "- 无"),
        "## 不确定性\n\n" + ("\n".join("- " + x for x in uncertainty) if uncertainty else "- 无显式不确定性"),
        "## 动作\n\n" + ("\n".join("- " + x for x in actions) if actions else "- 无"),
    ])
    cov = round(sum(1 for k in kws if k and k in text) / max(1, len(kws)), 3) if kws else 0.0
    stages["verify"] = {"coverage": cov, "evidence_n": len(evidence),
                        "status": "pass" if primary else "warn",
                        "truthfulness": "extractive_only; unverified"}
    # render
    stages["render"] = {"chars": len(text)}
    return {"schema": "dgtf.output_schedule.v1", "answer": text,
            "primary": primary, "evidence": evidence,
            "uncertainty": uncertainty, "actions": actions,
            "audit": stages,
            "note": "输出调度最小版：lean=有主答案时不拼全量材料；只调度/抽取，不生成新事实"}


def hybrid_schedule(pack: dict) -> dict[str, Any]:
    """保留当前答案为主，仅追加调度层的证据/不确定性/动作。"""
    sch = schedule(pack, "lean")
    base = _answer(pack) or sch.get("primary") or ""
    parts = [base.strip() or "（未形成可读结论）"]
    if sch.get("evidence"):
        parts += ["", "## 补充证据", ""] + ["- " + x for x in sch["evidence"]]
    if sch.get("uncertainty"):
        parts += ["", "## 补充不确定性", ""] + ["- " + x for x in sch["uncertainty"]]
    if sch.get("actions"):
        parts += ["", "## 补充动作", ""] + ["- " + x for x in sch["actions"]]
    text = chr(10).join(parts).strip()
    return {"schema": "dgtf.output_hybrid.v1", "answer": text,
            "base": base, "supplement": {"evidence": sch.get("evidence") or [],
                                           "uncertainty": sch.get("uncertainty") or [],
                                           "actions": sch.get("actions") or []},
            "mode": "hybrid: v2 primary + scheduler supplement",
            "note": "不改写主答案；仅追补证据/不确定性/动作"}


def dispatch(pack: dict, mode: str = "hybrid") -> dict[str, Any]:
    """输出模式骨架：shadow / full / lean / hybrid / replace。"""
    m = str(mode or "shadow").lower()
    if m not in ("shadow", "full", "lean", "hybrid", "replace"):
        m = "shadow"
    if m == "full":
        base = schedule(pack, "full")
    elif m == "lean":
        base = schedule(pack, "lean")
    elif m == "hybrid":
        base = hybrid_schedule(pack)
    elif m == "replace":
        base = schedule(pack, "lean")
    else:
        base = schedule(pack, "lean")
    return {"schema": "dgtf.output_dispatch.v1", "mode": m,
            "replace_v2": m == "replace",
            "include_full_process": m == "full",
            "answer": base.get("answer") or "",
            "source": base,
            "note": "replace 仅在选择模式下替换 v2；默认 shadow 不替换"}
