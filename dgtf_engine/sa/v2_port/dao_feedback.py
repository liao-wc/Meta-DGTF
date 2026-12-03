# -*- coding: utf-8 -*-
"""道审 → 自反馈/EML 候选（确定性，不调 LLM/网络）。

边界：
- 只产出引擎已支持的动作键（rounds_delta / thinking_hint），不造新动作；
- 道审只影响“候选生成”，是否应用仍由 EML 门槛/引擎决定；
- 没有 A/B 行为证据前，不宣称“已改变行为”。
"""
from __future__ import annotations


def _d(x) -> dict:
    return x if isinstance(x, dict) else {}


def _l(x) -> list:
    return x if isinstance(x, list) else []


def analyze(packed: dict) -> dict:
    views = _d(packed.get("views"))
    both = _d(views.get("both"))
    threads = len(_l(both.get("threads")))
    adj = len(_l(both.get("adjudications")))
    ac = _d(packed.get("all_closure"))
    residual = len(_l(ac.get("residual_risks")))
    not_do = len(_l(ac.get("not_do")))
    actions = len(_l(ac.get("actions")))
    decision = bool(str(ac.get("decision") or "").strip())
    q = _d(packed.get("quality"))
    ready = q.get("answer_ready")
    reason = str(q.get("answer_ready_reason") or "")
    zero_unclassified = (ready is False and not reason.strip())
    signals = []
    if both.get("entered") and threads > 0 and adj == 0 and residual == 0 \
            and not_do == 0 and actions > 0:
        signals.append("premature_all_candidate")
    if both.get("entered") and threads > 0 and decision and residual == 0 \
            and not_do == 0 and adj == 0:
        signals.append("tension_flattened_candidate")
    if zero_unclassified:
        signals.append("zero_unclassified_candidate")
    return {"signals": signals, "threads": threads, "adjudications": adj,
            "residual_risks": residual, "not_do": not_do, "actions": actions,
            "answer_ready": ready, "ready_reason": reason[:160],
            "note": "启发式；只进反馈候选，不自动否决"}


def candidates(packed: dict) -> list:
    a = analyze(packed)
    sig = set(a["signals"])
    rid = str(packed.get("id") or "")
    out = []
    if "premature_all_candidate" in sig:
        out.append({"kind": "guard",
                    "cond": {"issue": "dao_premature_all"},
                    "action": {"key": "rounds_delta", "layer": "all",
                               "delta": 1},
                    "readings": {"before": {"threads": a["threads"],
                                            "residual": a["residual_risks"],
                                            "actions": a["actions"]},
                                 "after": {"all_closure": "期望更晚/带 residual"}},
                    "why": "道审：all 可能过早闭合（有张力无 residual/裁决）"})
    if "tension_flattened_candidate" in sig:
        out.append({"kind": "schedule",
                    "cond": {"issue": "dao_tension_flattened"},
                    "action": {"key": "rounds_delta", "layer": "both",
                               "delta": 1},
                    "readings": {"before": {"threads": a["threads"],
                                            "adjudications": a["adjudications"]},
                                 "after": {"tension": "期望保留"}},
                    "why": "道审：张力被压平（有 threads 无 residual/裁决）"})
    if "zero_unclassified_candidate" in sig:
        out.append({"kind": "probe",
                    "cond": {"issue": "dao_zero_unclassified"},
                    "action": {"key": "thinking_hint",
                               "stages": ["assess_decidability",
                                          "adjudicate_sub_tristate"],
                               "value": "enabled"},
                    "readings": {"before": {"answer_ready": a["answer_ready"],
                                            "reason": a["ready_reason"]},
                                 "after": {"zero": "期望分类为诚实未知/待证"}},
                    "why": "道审：0 未分类，下一跑先补可判定/三态裁决"})
    for c in out:
        c["evidence"] = [rid] if rid else []
        c["source"] = "engine/dao"
    return out

