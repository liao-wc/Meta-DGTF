# -*- coding: utf-8 -*-
"""DGTF-Core v1：把“道生三阶”的初衷落成可执行不变量。

只做“过程保真”检查，不改变默认生成链、不调用 LLM。
输入：引擎 packed dict（当前 V2.x 产物）或最小 trace dict。
输出：PASS / FAIL / NA 与 fidelity 分数。

设计原则：
  · 先检查“是否允许/禁止”，再谈“质量好坏”；
  · NA 不冒充 PASS：没有证据的项明确标 NA；
  · 合法弃权（0/留白）是成功形态，不是失败。
"""
from __future__ import annotations

TRACE_SCHEMA = "dgtf.trace.v1"
FIDELITY_SCHEMA = "dgtf.fidelity.v1"

INVARIANTS = [
    {"id": "I0", "name": "0 不越权", "contract": "zero_contract",
     "text": "0 层只展开/悬置/探针，不得产出 answer/decision/action"},
    {"id": "I1", "name": "1 不行动且留不确定性", "contract": "one_contract",
     "text": "1 层只给答案集/证据/不确定性，不得产生 action"},
    {"id": "I2", "name": "& 保留败方", "contract": "both_argument",
     "text": "both 层必须保留 defeated/undecided 与综合论证，不得静默删除"},
    {"id": "I3", "name": "all 只闭合不改写", "contract": "all_closure",
     "text": "all 层只追加 decision/action/risk/provenance，不得重写前层"},
    {"id": "I4", "name": "provenance 可追", "contract": "provenance",
     "text": "可追到引擎版本/文件/提交，产物不是无源文本"},
    {"id": "I5", "name": "递归有界留痕", "contract": "rounds",
     "text": "进入的层必须有圈数与停止理由，不得无记录空转"},
    {"id": "I6", "name": "verified 不冒充 ready", "contract": "readiness",
     "text": "answer_quality=verified 但 answer_ready=false 时，必须写明截断/未完成原因"},
]


def _d(v):
    return v if isinstance(v, dict) else {}


def _l(v):
    return v if isinstance(v, list) else []


def _s(v):
    return str(v or "")


def _int(v, default=0):
    try:
        return int(v)
    except (TypeError, ValueError):
        return default


def build_trace(pack: dict | None) -> dict:
    """从 packed 产物抽取最小 trace（缺失字段保留 None，不伪造）。"""
    p = _d(pack)
    dt = _d(p.get("decision_trace"))
    q = _d(p.get("quality"))
    layers_src = _d(dt.get("layers"))
    layers = {}
    for entry in ("0", "1", "both", "all"):
        row = _d(layers_src.get(entry))
        layers[entry] = {
            "entered": bool(row.get("entered")),
            "rounds": row.get("rounds"),
            "stop": _s(row.get("stop")),
            "product_chars": len(_s(row.get("product"))),
        }
    contracts = {
        "zero_contract": p.get("zero_contract"),
        "one_contract": p.get("one_contract"),
        "both_argument": p.get("both_argument"),
        "all_closure": p.get("all_closure"),
    }
    try:
        from ..ontology import build_report as _ontology_report
        ontology = _ontology_report(p)
    except Exception:  # noqa: BLE001
        ontology = None
    _pf_trace = _l(_d(p.get("layer_scheduler")).get("trace"))
    _pf_push = sum(1 for x in _pf_trace
                   if _d(x).get("action") == "policy_frame_push")
    _pf_ret = sum(1 for x in _pf_trace
                  if _d(x).get("action") == "policy_frame_return")
    return {
        "schema": TRACE_SCHEMA,
        "question_type": dt.get("question_type") or q.get("qtype"),
        "route": _l(p.get("route") or dt.get("route")),
        "rounds": _d(p.get("rounds")),
        "layers": layers,
        "contracts": contracts,
        "provenance": p.get("provenance"),
        # ★ 2026-11-24：带上 llm_calls —— I3 需要区分「零 LLM 没产出」与
        #   「有 LLM 却不闭合」，否则两者都会被记成同一条硬失败。
        "llm_calls": _int(p.get("llm_calls"), 0),
        "quality": {"answer_ready": q.get("answer_ready"),
                    "answer_quality": q.get("answer_quality"),
                    "answer_ready_reason": q.get("answer_ready_reason")},
        "goal": _d(_d(p.get("layer_scheduler")).get("goal")),
        "policy_frames": {
            "push": _pf_push,
            "return": _pf_ret,
            "open": max(0, _pf_push - _pf_ret)},
        "packed": bool(p),
        "ontology": ontology,
    }


def _mk(i: dict, status: str, detail: str, evidence=None) -> dict:
    return {"id": i["id"], "name": i["name"], "status": status,
            "detail": detail, "evidence": evidence or {}}


def _check_zero(trace: dict) -> dict:
    i = INVARIANTS[0]
    zc = trace["contracts"].get("zero_contract")
    if not isinstance(zc, dict):
        return _mk(i, "NA", "无 zero_contract（该跑未记录 0 层契约）")
    no_actions = bool(zc.get("no_actions"))
    if not no_actions:
        return _mk(i, "FAIL", "0 层出现 action/越权", {"no_actions": no_actions})
    # ★ [v1.2] 0 层契约 ok=false 可能是“诚实未完成/证据不足”，不判越权；
    #   硬违规只看是否出现 action。
    return _mk(i, "PASS", "0 层无 action（不完整则记 partial）",
               {"contract_ok": bool(zc.get("ok")), "aspects": zc.get("aspects"),
                "probes": zc.get("probes"), "suspensions": zc.get("suspensions"),
                "gaps": zc.get("gaps")})


def _check_one(trace: dict) -> dict:
    i = INVARIANTS[1]
    oc = trace["contracts"].get("one_contract")
    if not isinstance(oc, dict):
        return _mk(i, "NA", "无 one_contract（该跑未记录 1 层契约）")
    if not bool(oc.get("no_actions")):
        return _mk(i, "FAIL", "1 层出现 action/越权")
    answers = _l(oc.get("answers"))
    tri = _d(oc.get("tri_distribution"))
    uncertainty = any(_int(tri.get(k)) > 0 for k in
                      ("undecidable", "partial")) if tri else False
    # ★ [v1.2] 1 层契约 ok=false 可能是“缺引用/未完成”，属于诚实缺口，不判越权；
    #   硬违规只看是否 action。
    return _mk(i, "PASS", "1 层无 action（不完整则记 partial）",
               {"contract_ok": bool(oc.get("ok")), "answers": len(answers),
                "citations_ok": oc.get("citations_ok"),
                "tri_distribution": tri, "uncertainty_present": uncertainty,
                "gaps": oc.get("gaps")})


def _check_both(trace: dict) -> dict:
    i = INVARIANTS[2]
    entered = bool((trace.get("layers") or {}).get("both", {}).get("entered"))
    ba = trace["contracts"].get("both_argument")
    if not entered:
        return _mk(i, "NA", "对撞层未进入（跳过/预算截断），不判违规")
    if not isinstance(ba, dict):
        return _mk(i, "NA", "无 both_argument（该跑未记录对撞层契约）")
    graph = _d(ba.get("argument_graph"))
    required = ("synthesis", "defeated", "undecided")
    missing = [k for k in required if k not in graph]
    if missing:
        return _mk(i, "FAIL", "论证图缺保留字段：%s" % ",".join(missing),
                   {"keys": list(graph.keys())})
    if not _s(graph.get("synthesis")).strip():
        return _mk(i, "FAIL", "对撞层已进入但论证图无综合 synthesis")
    # ★ [v1.1] 契约 ok=false 视为“诚实未完成”，不判硬违规；
    #   只要 synthesis/defeated/undecided 保留，张力就没有被静默删除。
    return _mk(i, "PASS", "both 保留 synthesis/defeated/undecided",
               {"contract_ok": bool(ba.get("ok")),
                "defeated": len(_l(graph.get("defeated"))),
                "undecided": len(_l(graph.get("undecided")))})


def _check_all(trace: dict) -> dict:
    i = INVARIANTS[3]
    entered = bool((trace.get("layers") or {}).get("all", {}).get("entered"))
    ac = trace["contracts"].get("all_closure")
    if not entered:
        return _mk(i, "NA", "元层未进入（跳过/预算截断），不判违规")
    if not isinstance(ac, dict):
        return _mk(i, "NA", "无 all_closure（该跑未记录元层契约）")
    missing = [k for k in ("decision", "residual_risks", "provenance", "actions")
               if k not in ac]
    if missing:
        return _mk(i, "FAIL", "all 闭合缺字段：%s" % ",".join(missing))
    if not _s(ac.get("decision")).strip():
        # ★ 2026-11-24：零 LLM 跑次元层没有产出能力，decision 空是必然的 ——
        #   判 NA（没跑）而不是 FAIL（违规）。只要有过 LLM 调用仍判 FAIL，
        #   「空闭合不得冒充」的保护不变。
        if _int(trace.get("llm_calls"), 0) == 0:
            return _mk(i, "NA",
                       "元层已进入但零 LLM 调用（模型不可用/熔断），未产出 decision")
        return _mk(i, "FAIL", "元层已进入但 all 无 decision")
    # ★ [v1.1] ok=false 视为“诚实未完成闭合”，不判硬违规；
    #   硬违规只看结构缺失/是否有 decision（空闭合不得冒充）。
    return _mk(i, "PASS", "all 只追加 decision/action/risk/provenance",
               {"contract_ok": bool(ac.get("ok")),
                "actions": len(_l(ac.get("actions"))),
                "residual_risks": len(_l(ac.get("residual_risks"))),
                "risk_transparency": ac.get("risk_transparency")})


def _check_provenance(trace: dict) -> dict:
    i = INVARIANTS[4]
    pv = trace.get("provenance")
    if not isinstance(pv, dict):
        return _mk(i, "NA", "无 provenance")
    missing = [k for k in ("engine_file", "engine_version", "git_sha")
               if not _s(pv.get(k)).strip()]
    if missing:
        return _mk(i, "FAIL", "provenance 缺：%s" % ",".join(missing))
    return _mk(i, "PASS", "provenance 完整",
               {"engine_version": pv.get("engine_version"),
                "git_sha": pv.get("git_sha")})


def _check_rounds(trace: dict) -> dict:
    i = INVARIANTS[5]
    layers = trace.get("layers") or {}
    entered = [k for k, v in layers.items() if v.get("entered")]
    if not entered:
        return _mk(i, "NA", "无层进入记录")
    _g = trace.get("goal") or {}
    _pf = trace.get("policy_frames") or {}
    if _pf.get("open"):
        return _mk(i, "NA", "policy 子帧未返回（预算截断），未进入正式层循环",
                   {"open_frames": _pf.get("open"), "push": _pf.get("push"),
                    "return": _pf.get("return")})
    if _g and not _g.get("start_completed", True):
        return _mk(i, "NA", "入口前缀未完成/截断，未进入正式层循环",
                   {"start_layers": _g.get("start_layers"),
                    "traversed": _g.get("traversed")})
    bad = []
    for k in entered:
        v = layers[k]
        n = _int(v.get("rounds"), 0)
        stop = _s(v.get("stop")).strip()
        if n < 1 or n > 20 or not stop:
            bad.append({"layer": k, "rounds": v.get("rounds"),
                        "stop": stop[:80]})
    if bad:
        return _mk(i, "FAIL", "进入层圈数/停止理由不合规", {"bad": bad[:5]})
    return _mk(i, "PASS", "进入层均有界且留停止理由",
               {"entered": entered})


def _check_readiness_honesty(trace: dict) -> dict:
    i = INVARIANTS[6]
    q = _d(trace.get("quality"))
    aq = str(q.get("answer_quality") or "")
    ar = q.get("answer_ready")
    if not aq:
        return _mk(i, "NA", "无 answer_quality 读数")
    if aq == "verified" and ar is False:
        reason = _s(q.get("answer_ready_reason")).strip()
        if not reason:
            return _mk(i, "FAIL", "verified 但未 ready，且无原因说明")
        return _mk(i, "PASS", "verified 但未 ready，已明确原因",
                   {"reason": reason[:160]})
    return _mk(i, "PASS", "ready/verified 状态无需截断说明",
               {"answer_ready": ar, "answer_quality": aq})


def validate_trace(trace: dict) -> dict:
    checks = [_check_zero(trace), _check_one(trace), _check_both(trace),
              _check_all(trace), _check_provenance(trace), _check_rounds(trace),
              _check_readiness_honesty(trace)]
    passed = sum(1 for c in checks if c["status"] == "PASS")
    failed = [c for c in checks if c["status"] == "FAIL"]
    na = [c for c in checks if c["status"] == "NA"]
    denom = passed + len(failed)
    fidelity = (passed / denom) if denom else None
    q = _d(trace.get("quality"))
    zc = trace["contracts"].get("zero_contract")
    oc = trace["contracts"].get("one_contract")
    legit_abstain = False
    if isinstance(zc, dict) and isinstance(oc, dict):
        tri = _d(oc.get("tri_distribution"))
        legit_abstain = (not bool(q.get("answer_ready"))
                         and bool(zc.get("ok"))
                         and any(_int(tri.get(k)) > 0
                                 for k in ("partial", "undecidable")))
    return {"schema": FIDELITY_SCHEMA,
            "packed": bool(trace.get("packed")),
            "invariants": checks,
            "fidelity": round(fidelity, 4) if fidelity is not None else None,
            "hard_failures": [c["id"] for c in failed],
            "na": [c["id"] for c in na],
            "legitimate_abstention": legit_abstain,
            "quality": q, "question_type": trace.get("question_type")}


def validate_pack(pack: dict) -> dict:
    return validate_trace(build_trace(pack))

