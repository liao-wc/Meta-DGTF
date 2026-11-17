# -*- coding: utf-8 -*-
"""分层答案与过程轨迹。

把一次产物拆成可追溯的层级：
- sublayer：0/1/both/all 每次完成时的账本快照答案
- subgoal：子目标的快照答案
- route：最终目标路线的答案
- convergence：最终收敛/解决答案
- stop：被迫停止时的停止点答案（native_at_stop / external fallback）
并生成 process_trace 时间线；不覆盖 answer_summary，只做投影。
"""
from __future__ import annotations
import hashlib, json, time
from pathlib import Path


def _text(x, n=1600):
    return str(x or "").strip()[:n]


def _view_answer(v):
    if not isinstance(v, dict):
        return ""
    r = _text(v.get("rendered"), 1800)
    if r:
        return r
    parts = []
    for c in (v.get("candidates") or [])[:5]:
        d = c.get("desc") if isinstance(c, dict) else c
        if str(d or "").strip():
            parts.append(str(d).strip())
    return "\n".join(parts)[:1800]


def _hash(text):
    return hashlib.sha256(str(text or "").encode("utf-8")).hexdigest()[:16]


def build(result: dict) -> dict:
    if not isinstance(result, dict):
        return {}
    views = result.get("views") or {}
    ls = result.get("layer_scheduler") or {}
    sd = result.get("solve_decision") or {}
    asum = result.get("answer_summary") or {}
    final = _text(asum.get("answer"), 5000)
    source = str(asum.get("answer_source") or "")
    asum_status = str(asum.get("answer_status") or "")
    route = list(result.get("route") or ls.get("route") or [])
    route_set = {str(x) for x in route}

    sublayers = {}
    for layer in ("0", "1", "both", "all"):
        v = views.get(layer)
        if not isinstance(v, dict):
            continue
        ans = _view_answer(v)
        sublayers[layer] = {
            "layer": layer,
            "answer": ans,
            "answer_sha": _hash(ans),
            "source": "layer_snapshot",
            "status": "completed" if layer in route_set else "observed",
            "answer_ready": False,
            "answer_quality": "process_snapshot",
            "counts": {
                "candidates": len(v.get("candidates") or []),
                "amps": len(v.get("amps") or []),
                "threads": len(v.get("threads") or []),
                "suspensions": len(v.get("suspensions") or []),
            },
            "stop_reason": _text(v.get("stop_reason"), 500),
            "trace_id": "layer-" + layer,
        }

    subgoals = []
    sg = ((result.get("oracle_panel") or {}).get("subgoal") or {})
    for i, item in enumerate(sg.get("subgoals") or []):
        q = _text(item.get("question") if isinstance(item, dict) else item, 500)
        if not q:
            continue
        # 用当前已观测层的候选做可追溯快照；不做伪独立推理。
        best = ""
        best_layer = ""
        for layer, v in views.items():
            if not isinstance(v, dict):
                continue
            for c in (v.get("candidates") or []):
                desc = str((c.get("desc") if isinstance(c, dict) else c) or "").strip()
                if desc and any(tok and tok in desc for tok in q.replace("？", "").split("，")[:2]):
                    best, best_layer = desc, layer
                    break
            if best:
                break
        subgoals.append({
            "id": "subgoal-%d" % (i + 1),
            "question": q,
            "answer": best,
            "answer_sha": _hash(best),
            "source": "subgoal_snapshot",
            "layer": best_layer,
            "status": "recorded" if best else "missing",
            "answer_ready": False,
        })

    _ra_audit = result.get("route_answer_audit") or {}
    if final and (not _ra_audit or float((_ra_audit or {}).get("coverage") or 0) <= 0):
        try:
            from dgtf_super_agent.src.dgtf_v2_port.visit_contract import audit_answer_text as _aat_h
            _pol_h = str(((ls.get("goal") or {}).get("policy")) or "dialectic")
            try:
                from dgtf_super_agent.src.dgtf_v2_port.quality_definition import audit_answer as _aa_h
                _ra_audit = _aa_h(result.get("task_profile") or {}, final, _pol_h)
            except Exception:  # noqa: BLE001
                _ra_audit = _aat_h(_pol_h, final)
        except Exception:  # noqa: BLE001
            _ra_audit = {}
    route_ans = {
        "route": route,
        "policy": str((((ls.get("goal") or {}).get("policy")) or "")),
        "route_goal": _text(((ls.get("goal") or {}).get("route_goal")), 1000),
        "answer": final,
        "answer_sha": _hash(final),
        "answer_source": source or "legacy_native",
        "answer_status": asum_status or "unknown",
        "answer_ready": bool(asum.get("answer_ready")),
        "answer_quality": asum.get("answer_quality") or "",
        "status": "route_completed" if bool(sd.get("route_end_reached")) else "partial_route",
        "contract": result.get("route_answer_contract") or {},
        "audit": _ra_audit,
        "completed_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "trace_id": "route",
    }

    convergence = {}
    if (sd.get("solve_stop") or sd.get("converge_stop")
            or sd.get("thesis_converged")):
        convergence = {
            "answer": final,
            "answer_sha": _hash(final),
            "answer_source": source or "legacy_native",
            "status": "solved" if sd.get("solve_stop") else "converged",
            "solve_stop": bool(sd.get("solve_stop")),
            "converge_stop": bool(sd.get("converge_stop")),
            "thesis_converged": bool(sd.get("thesis_converged")),
            "answer_ready": bool(asum.get("answer_ready")),
            "answer_quality": asum.get("answer_quality") or "",
            "reason": _text(sd.get("reason"), 500),
            "completed_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "trace_id": "convergence",
        }

    stop = {}
    if source in ("native_at_stop", "external_synthesis_fallback") or sd.get("budget_hit"):
        stop = {
            "answer": final,
            "answer_sha": _hash(final),
            "answer_source": source or "",
            "status": "partial_at_stop",
            "answer_ready": bool(asum.get("answer_ready")),
            "answer_quality": asum.get("answer_quality") or "",
            "reason": _text(asum.get("answer_ready_reason") or sd.get("reason"), 500),
            "paused": bool(sd.get("paused")),
            "budget_hit": bool(sd.get("budget_hit")),
            "trace_id": "stop",
        }

    trace = []
    seq = 0
    def ev(layer, action, why="", **extra):
        nonlocal seq
        seq += 1
        rec = {"seq": seq, "layer": layer, "action": action,
               "why": _text(why, 500), "at": time.strftime("%Y-%m-%dT%H:%M:%S")}
        rec.update(extra)
        trace.append(rec)
    for x in (ls.get("trace") or []):
        if isinstance(x, dict):
            ev(x.get("layer"), x.get("action") or "scheduler",
               x.get("why") or "", policy=x.get("policy") or "",
               enforced=bool(x.get("enforced")))
    if subgoals:
        ev(None, "subgoal_signal", "oracle 给出子目标 %d 条" % len(subgoals),
           n=len(subgoals))
    else:
        ev(None, "subgoal_signal", "oracle 未给出子目标；按当前层状态继续选择",
           n=0, signal="missing")
    for layer, ans in sublayers.items():
        ev(layer, "layer_answer", "层完成/观测时快照",
           answer_sha=ans["answer_sha"], counts=ans["counts"])
    ev(None, "route_answer", "最终路线答案",
       route=route, answer_sha=route_ans["answer_sha"])
    if convergence:
        ev(None, "convergence_answer", convergence.get("reason") or "",
           status=convergence["status"], answer_sha=convergence["answer_sha"])
    if stop:
        ev(None, "stop_answer", stop.get("reason") or "",
           source=stop["answer_source"], answer_sha=stop["answer_sha"])

    out = {
        "schema": "dgtf.answer_hierarchy.v1",
        "levels": ["sublayer", "subgoal", "route", "convergence", "stop"],
        "sublayers": sublayers,
        "subgoals": subgoals,
        "subgoal_n": len(subgoals),
        "subgoal_signal": "present" if subgoals else "missing",
        "route_answer": route_ans,
        "convergence_answer": convergence,
        "stop_answer": stop,
        "final": {
            "answer": final,
            "answer_sha": _hash(final),
            "answer_source": source or "legacy_native",
            "answer_status": asum_status or "unknown",
            "answer_ready": bool(asum.get("answer_ready")),
            "answer_quality": asum.get("answer_quality") or "",
        },
        "trace": trace,
        "trace_n": len(trace),
        "route": route,
        "built_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
    }
    result["answer_hierarchy"] = out
    result["process_trace"] = trace
    return out
