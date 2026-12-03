# -*- coding: utf-8 -*-
"""三段审计：运行中（trace）/ 输出前（result）/ 输出后（artifacts）。"""
from __future__ import annotations
import json
from pathlib import Path


def _d(v):
    return v if isinstance(v, dict) else {}


def _l(v):
    return v if isinstance(v, list) else []


def _findings(checks):
    return {"schema": "dgtf.audit_stage.v1",
            "status": "fail" if any(c["status"] == "fail" for c in checks) else
                      ("warn" if any(c["status"] == "warn" for c in checks) else "pass"),
            "checks": checks}


def audit_pre_input(payload: dict) -> dict:
    """输入前：问题/预算/路线/格式基本合法性。"""
    p = _d(payload); checks = []
    q = str(p.get("question") or "")
    checks.append({"id": "input.question", "status": "pass" if 2 <= len(q) <= 20000 else "fail",
                   "detail": "len=%d" % len(q)})
    checks.append({"id": "input.route",
                   "status": "pass" if p.get("route") or p.get("mode") else "warn",
                   "detail": "route=%s mode=%s" % (p.get("route"), p.get("mode"))})
    checks.append({"id": "input.budget",
                   "status": "pass" if p.get("max_tokens") is not None or p.get("max_minutes") is not None else "warn",
                   "detail": "tokens=%s minutes=%s" % (p.get("max_tokens"), p.get("max_minutes"))})
    return _findings(checks)


def audit_post_input(payload: dict) -> dict:
    """输入后：规范化字段/子问题/配置是否可执行。"""
    p = _d(payload); checks = []
    checks.append({"id": "input.normalized_question",
                   "status": "pass" if str(p.get("question") or "").strip() else "fail",
                   "detail": "question_ok"})
    checks.append({"id": "input.plan",
                   "status": "pass" if p.get("route") or p.get("entry") or p.get("mode") else "warn",
                   "detail": "route_or_mode"})
    checks.append({"id": "input.subquestions",
                   "status": "pass" if p.get("sub_questions") or p.get("pools") else "warn",
                   "detail": "subq=%s" % bool(p.get("sub_questions") or p.get("pools"))})
    checks.append({"id": "input.config",
                   "status": "pass" if p.get("config") or p.get("mode") else "warn",
                   "detail": "config_present"})
    return _findings(checks)


def audit_runtime(result: dict) -> dict:
    """运行中：层/圈/停/跳转栈/契约留痕。"""
    r = _d(result); ls = _d(r.get("layer_scheduler")); sd = _d(r.get("solve_decision"))
    checks = []
    trace = _l(ls.get("trace"))
    executed = [x for x in trace if isinstance(x, dict) and x.get("action") == "executed"]
    checks.append({"id": "runtime.executed", "status": "pass" if executed else "warn",
                   "detail": "executed=%d" % len(executed)})
    layers = _d((_d(r.get("decision_trace"))).get("layers"))
    bad = [k for k, v in layers.items() if _d(v).get("entered") and
           (not _d(v).get("rounds") or not str(_d(v).get("stop") or "").strip())]
    checks.append({"id": "runtime.rounds_stop", "status": "fail" if bad else "pass",
                   "detail": "bad=%s" % (bad[:5])})
    js = _d(ls.get("jump_stack"))
    checks.append({"id": "runtime.jump_stack",
                   "status": "pass" if js else "warn",
                   "detail": "depth=%s root_done=%s" % (js.get("depth"), js.get("root_done"))})
    checks.append({"id": "runtime.stop_decision",
                   "status": "pass" if sd else "warn",
                   "detail": "stop=%s paused=%s" % (sd.get("stop"), sd.get("paused"))})
    return _findings(checks)


def audit_pre_output(result: dict) -> dict:
    """输出前：答案、质量、契约、证据、不确定性、oracle 审计。"""
    r = _d(result); q = _d(r.get("quality")); checks = []
    ans = r.get("answer_summary") or r.get("standalone_answer") or r.get("answer")
    checks.append({"id": "pre.answer_present", "status": "pass" if ans else "warn",
                   "detail": "answer_empty" if not ans else "answer_present"})
    if q.get("answer_ready") is False:
        checks.append({"id": "pre.ready_reason",
                       "status": "fail" if not str(q.get("answer_ready_reason") or "").strip() else "pass",
                       "detail": "not_ready_no_reason" if not str(q.get("answer_ready_reason") or "").strip()
                                 else "reason_present"})
    else:
        checks.append({"id": "pre.ready_reason", "status": "pass", "detail": "ready_or_unknown"})
    ac = _d(r.get("all_closure"))
    checks.append({"id": "pre.all_closure",
                   "status": "pass" if ac.get("decision") else "warn",
                   "detail": "decision=%s" % bool(ac.get("decision"))})
    op = _d(r.get("oracle_panel"))
    checks.append({"id": "pre.oracle_audit",
                   "status": "pass" if op.get("action") else "warn",
                   "detail": "action=%s probe=%s" % (op.get("action"), _d(op.get("probe")).get("n"))})
    checks.append({"id": "pre.evidence",
                   "status": "pass" if r.get("retrieval") or r.get("pools") else "warn",
                   "detail": "retrieval_or_pools"})
    return _findings(checks)


def audit_post_output(md_path, packed_path) -> dict:
    """输出后：文件存在、packed 可读、md/packed 可追、审计字段。"""
    md = Path(md_path); pk = Path(packed_path); checks = []
    checks.append({"id": "post.md_exists", "status": "pass" if md.is_file() else "fail",
                   "detail": str(md.name)})
    checks.append({"id": "post.packed_exists", "status": "pass" if pk.is_file() else "fail",
                   "detail": str(pk.name)})
    d = {}
    if pk.is_file():
        try:
            d = json.loads(pk.read_text(encoding="utf-8"))
        except Exception as e:  # noqa: BLE001
            checks.append({"id": "post.packed_json", "status": "fail", "detail": str(e)[:120]})
        else:
            checks.append({"id": "post.packed_json", "status": "pass", "detail": "ok"})
    checks.append({"id": "post.provenance",
                   "status": "pass" if _d(d.get("provenance")).get("git_sha") else "warn",
                   "detail": str(_d(d.get("provenance")).get("git_sha"))})
    checks.append({"id": "post.oracle_panel",
                   "status": "pass" if _d(d.get("oracle_panel")).get("action") else "warn",
                   "detail": str(_d(d.get("oracle_panel")).get("action"))})
    return _findings(checks)
