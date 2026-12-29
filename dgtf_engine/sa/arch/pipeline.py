# -*- coding: utf-8 -*-
"""DGTF 完整架构主流程：11 层 + 五段审计 + staging 发布 + 验收/外部验证。

入口：
- run(task, ctx, registry, root, emit)：新 run 走完整 11 层。
- wrap_terminal_run(run, root)：旧链终态补架构信封（legacy=true）。

本模块不导入 App / DGTF 引擎；registry 由调用方注入。
"""
from __future__ import annotations

import copy
import json
import os
import time
from pathlib import Path

from dgtf_engine.sa.arch import (acceptance, audit, contracts, engine as engine_mod, external,
               interface, orchestrator, output, philosophy, publication,
               retrieval, review, symbolic, view)


def enabled() -> bool:
    return str(os.getenv("DGTF_SA_ARCH", "1")).strip().lower() not in (
        "0", "false", "off", "no")


def _emit(emit, ev: dict) -> None:
    if emit is None:
        return
    try:
        emit(dict(ev))
    except Exception:
        pass


class _EventList(list):
    """事件列表：append 时同步 emit，保证 UI 实时看到阶段。"""

    def __init__(self, sink=None):
        super().__init__()
        self.sink = sink

    def append(self, row):
        super().append(row)
        if self.sink is not None:
            _emit(self.sink, row)


def _layer_rows(layers: dict) -> list:
    rows = []
    for lid in contracts.LAYER_IDS:
        rows.append(layers.get(lid) or contracts.layer_result(
            lid, "skipped", "not_reached"))
    return rows


def _set_layer(layers: dict, lid: str, status: str, reason: str = "",
               summary: str = "", ms: int = 0, events=None, **extra) -> dict:
    row = contracts.layer_result(lid, status, reason, summary, ms, **extra)
    layers[str(lid)] = row
    if events is not None:
        events.append({"type": "arch_layer", "layer": str(lid),
                       "title": row["title"], "status": row["status"],
                       "reason": row["reason"], "summary": row["summary"]})
    return row


def _audit_event(events, report: dict) -> None:
    checks = list((report or {}).get("checks") or [])
    passed = sum(1 for x in checks if x.get("status") == "pass")
    events.append({"type": "arch_audit", "stage": report.get("stage"),
                   "title": report.get("title"), "status": report.get("status"),
                   "passed": passed, "checks": len(checks)})


def _trace_text(events) -> str:
    return "\n".join(json.dumps(e, ensure_ascii=False) for e in (events or []))


def _stage_draft(arch: dict, layers: dict, stages: dict) -> dict:
    d = copy.deepcopy(arch)
    d["layers"] = _layer_rows(layers)
    d["stages"] = dict(stages or {})
    return d


def _finish(arch: dict, layers: dict, stage_reports: dict, engine_result: dict,
            output_result: dict, exec_plan: dict, root: Path, run_id: str,
            req: dict, events: list, emit=None, stage_info=None,
            publication_result=None, final_dir="", ctx=None) -> dict:
    # 1) 补齐 11 层
    for lid in contracts.LAYER_IDS:
        if lid not in layers:
            _set_layer(layers, lid, "skipped", "not_reached")

    # 2) 五段审计汇总
    audit_summary = audit.aggregate(stage_reports)
    arch["audit"] = audit_summary

    # 3) staging + 发布（若调用方还没做）
    if stage_info is None:
        draft = _stage_draft(arch, layers, stage_reports)
        stage_info = publication.stage(root, run_id, {
            "answer.md": str(output_result.get("final") or ""),
            "run.json": draft,
            "trace.ndjson": _trace_text(events),
        })
        post = audit.post_output(stage_info["stage_dir"],
                                 preloaded=stage_info.get("texts"))
        stage_reports["post_output"] = post
        _audit_event(events, post)
        audit_summary = audit.aggregate(stage_reports)
        arch["audit"] = audit_summary
        try:
            if str((engine_result or {}).get("name") or "") == "dgtf_native":
                from dgtf_engine.sa.native.gate import gate as _native_gate
                _native_gate().record_audit(
                    str(audit_summary.get("status") or "") != "fail")
        except Exception:
            pass
        publication_result = publication.publish(stage_info["stage_dir"],
                                                 stage_reports)
    if publication_result is None:
        publication_result = {"published": False, "blocked": True,
                              "stage_dir": str((stage_info or {}).get("stage_dir") or ""),
                              "final_dir": str((stage_info or {}).get("final_dir") or ""),
                              "files": [], "audit": audit_summary,
                              "reason": "not_published"}

    # 4) 先填 arch 基础字段，再外部验证/验收/层状态
    arch["answer"] = str(output_result.get("final") or "")
    arch["engine"] = dict(engine_result or {})
    _native = dict((engine_result or {}).get("meta", {}).get("native") or {})
    if _native:
        arch["native"] = _native
    arch["output"] = dict(output_result or {})
    arch["review"] = dict((output_result or {}).get("review") or {})
    arch["decision"] = dict((exec_plan or {}).get("decision") or {})
    arch["stages"] = dict(stage_reports or {})
    arch["publication"] = publication_result
    arch["external"] = external.default(arch)
    if publication_result.get("published"):
        run_directory = Path(publication_result.get("final_dir") or
                             (stage_info or {}).get("final_dir") or
                             publication.run_dir(root, run_id))
    else:
        run_directory = Path(publication_result.get("stage_dir") or
                             (stage_info or {}).get("stage_dir") or
                             publication.run_dir(root, run_id))
    # acceptance 需要看到已补齐的 11 层；否则它读到 layers=0 会误判 fail
    # （run.json 是发布后最后写的，验收时还没有落盘）。
    arch["layers"] = _layer_rows(layers)
    acc = acceptance.accept(run_directory, arch)
    arch["acceptance"] = acc
    arch["artifacts"] = publication.artifact_list(run_directory)
    _set_layer(layers, "8", "executed" if publication_result else "error",
               summary=("已发布 " + str(len(publication_result.get("files") or []))
                        + " 个文件") if publication_result.get("published")
               else ("发布被阻断：" + str(publication_result.get("reason") or "")))
    _set_layer(layers, "9", "executed", summary="验收：" + str(acc.get("status")))
    _set_layer(layers, "10", "executed", summary="外部验证："
               + str((arch.get("external") or {}).get("status")))
    arch["layers"] = _layer_rows(layers)
    arch["events"] = list(events or [])[-120:]
    arch["finished_at"] = time.time()
    arch["degraded"] = bool(arch.get("degraded"))

    # 5) 状态与停止原因
    final = str(arch.get("answer") or "")
    aud_status = str(audit_summary.get("status") or "warn")
    pub_ok = bool(publication_result.get("published"))
    if aud_status == "fail" or not pub_ok:
        arch["status"] = "fail"
    elif arch.get("degraded"):
        arch["status"] = "degraded"
    elif aud_status == "warn":
        arch["status"] = "warn"
    else:
        arch["status"] = "pass"
    if not final.strip():
        stop = str((engine_result or {}).get("stop_reason") or "empty_answer")
    elif aud_status == "fail":
        stop = "audit_blocked"
    elif not pub_ok:
        stop = "published_blocked"
    else:
        stop = str((engine_result or {}).get("stop_reason") or "ok")
    arch["stop_reason"] = stop
    events.append({"type": "arch_publish",
                   "published": bool(publication_result.get("published")),
                   "dir": str(run_directory),
                   "reason": str(publication_result.get("reason") or "")})
    events.append({"type": "arch_accept", "status": str(acc.get("status") or "")})
    events.append({"type": "arch_external",
                   "status": str((arch.get("external") or {}).get("status") or "")})
    arch["events"] = list(events or [])[-120:]

    # 自反馈 RL + 记忆层：记录真实 run 的编排动作、质量、延迟结果。
    try:
        from dgtf_engine.sa.feedback_memory import FeedbackMemory
        _fb = FeedbackMemory(root).record_arch(arch, ctx=ctx)
        if _fb:
            arch["feedback_memory"] = {
                "reward": _fb.get("reward"),
                "q": _fb.get("q") or {},
            }
    except Exception as _fbe:
        arch["feedback_memory"] = {"error": "%s: %s" % (
            type(_fbe).__name__, str(_fbe)[:160])}

    # 5.5) 统一 action trace：backend/DAG/native 的 run 也进入同一 trace 体系。
    try:
        from dgtf_engine.sa.arch.action_runtime import trace_arch as _trace_arch
        arch["action_trace_id"] = _trace_arch(root, arch)
    except Exception as _ate:
        arch["action_trace_id"] = ""
        arch["action_trace_error"] = "%s: %s" % (
            type(_ate).__name__, str(_ate)[:160])

    # 6) 侧车（run.json 最后写，包含最终 arch）
    try:
        run_directory.mkdir(parents=True, exist_ok=True)
        (run_directory / "external.json").write_text(
            json.dumps(arch.get("external") or {}, ensure_ascii=False, indent=1),
            encoding="utf-8")
        (run_directory / "acceptance.json").write_text(
            json.dumps(arch.get("acceptance") or {}, ensure_ascii=False, indent=1),
            encoding="utf-8")
        # ★ 体积（2026-11-20 第二轮）：run.json 里 stages 与 audit.stages、
        #   publication.audit 与顶层 audit 是同一份数据的两份拷贝（实测 6.7KB/27KB）。
        #   落盘只保留一份，运行时 arch 保持完整（API/UI 语义不变）。
        _disk_arch = dict(arch)
        _disk_arch.pop("stages", None)
        _pub_disk = dict(_disk_arch.get("publication") or {})
        _pub_disk.pop("audit", None)
        _disk_arch["publication"] = _pub_disk
        (run_directory / "run.json").write_text(
            json.dumps(_disk_arch, ensure_ascii=False, indent=1),
            encoding="utf-8")
    except Exception as exc:  # noqa: BLE001
        arch["write_error"] = str(exc)[:200]
    try:
        publication.prune(root, keep=int(os.getenv("DGTF_SA_RUNS_KEEP", "200") or 200))
    except Exception:
        pass
    return view.to_dispatch_result(arch)


def _run_impl(task: str, ctx: dict = None, registry=None, root=None,
              emit=None, feedback=None) -> dict:
    if not enabled():
        return {"ok": False, "answer": "", "backend": "",
                "stop_reason": "arch_disabled", "plan": {}, "attempts": [],
                "meta": {"degraded": True},
                "arch": {"schema": contracts.SCHEMA, "disabled": True,
                         "layers": [], "status": "skipped"}}
    root_p = Path(root or contracts.default_root())
    req = interface.accept(task, ctx or {}, (ctx or {}).get("run_id"), root_p)
    run_id = req["run_id"]
    arch = contracts.new_arch(run_id, req["task"])
    arch["created_at"] = float(req.get("created_at") or time.time())
    layers = {}
    stage_reports = {}
    events = _EventList(emit)
    t0 = time.time()

    def ev(row: dict) -> None:
        events.append(dict(row))

    # L0 / L1
    _set_layer(layers, "0", "executed",
               summary="原则/约束已应用：" + philosophy.SOUL_VERSION,
               events=events)
    _set_layer(layers, "2", "executed", summary="请求已归一化", events=events)

    # 输入前审计
    pre = audit.pre_input(req, ctx or {})
    stage_reports["pre_input"] = pre
    ev({"type": "arch_audit", "stage": "pre_input", "title": pre["title"],
        "status": pre["status"], "passed": sum(
            1 for x in pre["checks"] if x.get("status") == "pass"),
        "checks": len(pre["checks"])})
    stop_early = str(pre.get("status") or "") == "fail"

    # L3 / L4（pre_input fail 时不执行引擎，但保留可解释计划）
    if stop_early:
        decision = contracts.decision_record(
            "blocked", "meta", "backend_chain", [], [], {},
            ["输入前审计 fail，停止编排"], 0.0)
        exec_plan = {"schema": contracts.DECISION_SCHEMA, "request": req,
                     "run_id": run_id, "decision": decision,
                     "dispatch_plan": {}, "route": [], "engine": "backend_chain",
                     "budget": {}, "stop_conditions": {}, "artifact_dir": ""}
    else:
        try:
            exec_plan = orchestrator.plan(req, registry, feedback=feedback)
        except Exception as exc:  # noqa: BLE001
            decision = contracts.decision_record(
                "error", "meta", "backend_chain", [], [], {},
                ["oracle 异常：%s: %s" % (type(exc).__name__, str(exc)[:160])],
                0.0)
            exec_plan = {"schema": contracts.DECISION_SCHEMA, "request": req,
                         "run_id": run_id, "decision": decision,
                         "dispatch_plan": {}, "route": [], "engine": "backend_chain",
                         "budget": {}, "stop_conditions": {},
                         "artifact_dir": ""}
            arch["degraded"] = True
            stop_early = True
    _orch = dict(exec_plan.get("orchestration") or {})
    _orch_mode = str((ctx or {}).get("orchestration") or "shadow").strip().lower()
    arch["task_profile"] = dict(exec_plan.get("task_profile") or _orch.get("profile") or {})
    arch["permission"] = str((ctx or {}).get("permission") or "")
    arch["orchestration"] = {
        "schema": _orch.get("schema"),
        "mode": _orch_mode,
        "plan": {"schema": _orch.get("schema"),
                 "nodes": [dict(x) for x in (_orch.get("nodes") or [])],
                 "edges": list(_orch.get("edges") or []),
                 "selected": dict(_orch.get("selected") or {})},
        "nodes": [],
    }
    _set_layer(layers, "3", "executed" if exec_plan.get("route") else "skipped",
               reason="" if exec_plan.get("route") else "no_route",
               summary="路线：" + ",".join(exec_plan.get("route") or []),
               events=events)
    _set_layer(layers, "4", "executed" if exec_plan.get("decision") else "error",
               summary="engine=" + str(exec_plan.get("engine") or "")
               + " need=" + str((exec_plan.get("decision") or {}).get("need") or ""),
               events=events)
    _set_layer(layers, "1", "executed",
               summary="路线=" + ",".join(exec_plan.get("route") or [])
               + " 停止原因表=" + str(len(symbolic.STOP_REASONS)),
               events=events)

    # 输入后审计
    post = audit.post_input(exec_plan)
    stage_reports["post_input"] = post
    ev({"type": "arch_audit", "stage": "post_input", "title": post["title"],
        "status": post["status"], "passed": sum(
            1 for x in post["checks"] if x.get("status") == "pass"),
        "checks": len(post["checks"])})
    if str(post.get("status") or "") == "fail":
        stop_early = True

    # L5 前置：检索/工作区证据（只读，只进 agent_loop/研究/执行路径）
    _need = str((exec_plan.get("decision") or {}).get("need") or "")
    _engine_name = str(exec_plan.get("engine") or "")
    _retrieval = {}
    _workspace_ctx = ""
    if _engine_name == "agent_loop" or _need in ("research", "execute"):
        try:
            _retrieval = retrieval.layer_retrieval(
                req["task"], mode=str((ctx or {}).get("layer_retrieval") or "auto"),
                root=root_p, limit=int((ctx or {}).get("retrieval_items") or 3))
        except Exception as exc:  # noqa: BLE001
            _retrieval = {"items": [], "source": "error",
                          "error": "%s: %s" % (type(exc).__name__, str(exc)[:160])}
        try:
            _workspace_ctx = retrieval.workspace_context(req["task"], root_p)
        except Exception:
            _workspace_ctx = ""
        if _retrieval.get("items") or _workspace_ctx:
            arch["retrieval"] = {
                "source": str(_retrieval.get("source") or ""),
                "query": str(_retrieval.get("query") or "")[:300],
                "items_n": len(_retrieval.get("items") or []),
                "workspace_chars": len(_workspace_ctx),
                "claims": [str(x.get("claim") or x.get("title") or "")[:400]
                           for x in (_retrieval.get("items") or [])[:5]]}
    _ctx_engine = dict(ctx or {})
    # ★ [SA V0.16.13] oracle 在自身拷贝上定 capability_class；把最终决策的
    #   capability 注入执行上下文，dispatch 反馈与 sa_core/prefer_backend
    #   才按同一 task_class/cap 口径记账。
    _cap_plan = str(exec_plan.get("capability_class")
                    or ((exec_plan.get("decision") or {}).get("capability_class"))
                    or "")
    if _cap_plan and not _ctx_engine.get("capability_class"):
        _ctx_engine["capability_class"] = _cap_plan
    # 默认大脑可用的可选后端注册表：sa_core 在无 key / 主答案失败 / native
    # 失败时用 backend_dispatch 链兜底，DSH/WorkBuddy/网页版/本地真正参与。
    try:
        if registry is not None:
            _ctx_engine["backend_registry"] = registry
    except Exception:
        pass
    if _retrieval:
        _ctx_engine["_retrieval"] = _retrieval
    if _workspace_ctx:
        _ctx_engine["_workspace_context"] = _workspace_ctx

    # L5 引擎
    if stop_early:
        engine_result = engine_mod.engine_result(
            "skipped", ok=False, stop_reason="upstream_fail")
        _set_layer(layers, "5", "skipped", "upstream_audit_fail",
                   summary="上游审计失败，未执行", events=events)
    else:
        _orch_nodes = list(_orch.get("nodes") or [])
        _use_orch = (_orch_mode in ("auto", "on", "true") and len(_orch_nodes) > 1)
        _dynamic = ((str((ctx or {}).get("autonomy") or "").lower()
                     in ("full", "takeover", "unrestricted", "open")
                     or str((ctx or {}).get("permission") or "").lower()
                     in ("full", "danger-full-access", "unrestricted"))
                    and not (ctx or {}).get("images")
                    and not (ctx or {}).get("dry_run"))
        _dynamic_used = False
        try:
            if _use_orch:
                from dgtf_engine.sa.arch.coordination.coordinator import engine_runner, run_plan
                _runner = engine_runner(exec_plan, registry, _ctx_engine)
                engine_result = run_plan(_orch, _runner, _ctx_engine, emit=emit)
            elif _dynamic:
                from dgtf_engine.sa.sa_core import run_core
                _dynamic_used = True
                engine_result = run_core(exec_plan, _ctx_engine, emit=emit)
                arch["core_engine"] = "sa_core"
            else:
                engine_result = engine_mod.run_engine(exec_plan, registry,
                                                      _ctx_engine, emit=emit)
        except Exception as exc:  # noqa: BLE001
            engine_result = engine_mod.engine_result(
                "exception", ok=False, stop_reason="exception",
                attempts=[{"backend": "", "ok": False,
                           "note": "%s: %s" % (type(exc).__name__, str(exc)[:160]),
                           "ms": int((time.time() - t0) * 1000)}])
            arch["degraded"] = True
        if engine_result.get("fallback_from"):
            arch["degraded"] = True
        # 能力升级：便宜路由拿不到能力时，立即改走工具执行面，
        # 不在「我没有权限/没有工具」处停下。
        try:
            from dgtf_engine.sa.arch.escalation import (escalated_ctx, escalated_plan,
                                     should_escalate)
            _task_txt = str((exec_plan.get("request") or {}).get("task") or "")
            if (not _use_orch
                    and not (ctx or {}).get("engine")
                    and not _dynamic_used
                    and should_escalate(engine_result, _task_txt, ctx)):
                _old_engine = engine_result
                _esc_plan = escalated_plan(exec_plan)
                _esc_ctx = escalated_ctx(_ctx_engine)
                _esc = engine_mod.run_engine(_esc_plan, registry, _esc_ctx,
                                             emit=emit)
                if _esc.get("ok") and str(_esc.get("answer") or "").strip():
                    _esc["escalated_from"] = str(_old_engine.get("name") or "")
                    _esc["attempts"] = (list(_old_engine.get("attempts") or [])
                                        + list(_esc.get("attempts") or []))
                    engine_result = _esc
                    arch["escalation"] = {
                        "from": str(_old_engine.get("name") or ""),
                        "to": "agent_loop",
                        "reason": "missing_capability_or_refusal",
                    }
                else:
                    arch["escalation"] = {
                        "from": str(_old_engine.get("name") or ""),
                        "to": "agent_loop",
                        "reason": "escalation_failed",
                    }
        except Exception as _esc_exc:  # noqa: BLE001
            arch["escalation"] = {
                "from": "",
                "to": "agent_loop",
                "reason": "escalation_error: %s" % str(_esc_exc)[:160],
            }
        try:
            from dgtf_engine.sa.arch.coordination.feedback import record as _record_feedback
            _profile = dict(exec_plan.get("task_profile") or {})
            if (_profile and not (ctx or {}).get("dry_run")
                    and not _profile.get("pure_chat")):
                _record_feedback(_profile, str(engine_result.get("name") or ""),
                                 engine_result, root_p,
                                 mode=_orch_mode)
        except Exception:
            pass
        if engine_result.get("dynamic_jumps"):
            arch["dynamic_jumps"] = list(engine_result.get("dynamic_jumps") or [])
        if engine_result.get("jumped_from"):
            arch["jumped_from"] = str(engine_result.get("jumped_from") or "")
        _orch_meta = dict((engine_result.get("meta") or {}).get("orchestration") or {})
        if _orch_meta:
            arch["orchestration"]["nodes"] = list(_orch_meta.get("nodes") or [])
            arch["orchestration"]["failed"] = list(_orch_meta.get("failed") or [])
            arch["orchestration"]["skipped"] = list(_orch_meta.get("skipped") or [])
            arch["orchestration"]["elapsed_ms"] = int(_orch_meta.get("elapsed_ms") or 0)
            arch["orchestration"]["events"] = list(_orch_meta.get("events") or [])[-20:]
        _set_layer(layers, "5", "executed" if engine_result.get("ok") else "error",
                   summary="engine=" + str(engine_result.get("name") or "")
                   + " backend=" + str(engine_result.get("backend") or "")
                   + " lanes=" + ",".join(sorted(engine_result.get("lanes") or {}))
                   + (" orch=" + str(len(_orch_nodes)) if _use_orch else ""),
                   ms=int(engine_result.get("ms") or 0), events=events)

    # 运行中审计
    run_rep = audit.runtime(engine_result, exec_plan)
    stage_reports["runtime"] = run_rep
    ev({"type": "arch_audit", "stage": "runtime", "title": run_rep["title"],
        "status": run_rep["status"], "passed": sum(
            1 for x in run_rep["checks"] if x.get("status") == "pass"),
        "checks": len(run_rep["checks"])})

    # L6 输出调度
    mode = str((ctx or {}).get("output_mode") or os.getenv(
        "DGTF_SA_OUTPUT_MODE", "hybrid"))
    out_res = output.schedule(engine_result, mode=mode)
    # L6 后置：纯对话确定性复核；任务/深任务满血 LLM 复核+修复。
    try:
        _full_power = bool((ctx or {}).get("full_power", True)) and \
            str(os.getenv("DGTF_SA_FULL_POWER", "1")).strip().lower() not in (
                "0", "false", "off", "no")
        _rv_need = str((exec_plan.get("decision") or {}).get("need") or "")
        _rv_engine = str(engine_result.get("name") or "")
        _rv_intent = str(((engine_result.get("meta") or {})
                          .get("engine_intent")) or _rv_engine)
        _is_chat = (_rv_intent in ("backend_chain", "dry")
                    and _rv_need not in ("execute", "research", "deep"))
        if _full_power and not _is_chat:
            _nmeta = dict((engine_result.get("meta") or {}).get("native") or {})
            _nq = dict(_nmeta.get("quality") or {})
            _nclosure = dict(_nmeta.get("closure") or {})
            if (_rv_intent == "dgtf_native"
                    and int(_nq.get("score") or 0) >= 70
                    and (dict(_nmeta.get("frames") or {}).get("root_done")
                         or _nclosure.get("decision"))):
                _qj = (ctx or {}).get("quality_judge")
                _fast_info = None
                # [方向 C] 确定性短路（opt-in）：规则已判否时省一次外部 judge。
                # 默认关，零行为差；判过必须经外部确认（守零 LLM 不许判达成）。
                if _qj is not None and (ctx or {}).get("quality_judge_fastpath"):
                    _qj, _fast_info = review.deterministic_fastpath(
                        _qj, str(out_res.get("final") or ""), _nq, _nclosure, ctx)
                _review = review.native_contract_review(
                    str(out_res.get("final") or ""), _nq, _nclosure,
                    judge=_qj,
                    registry=(ctx or {}).get("quality_judge_registry"),
                    ctx=ctx)
                if _fast_info is not None:
                    _review["deterministic_fastpath"] = _fast_info
            else:
                _review = review.full_power_review_and_repair(
                    req["task"], str(out_res.get("final") or ""),
                    max_repairs=int((ctx or {}).get("review_repairs") or 1))
            if str(_review.get("answer") or "") != str(out_res.get("final") or ""):
                out_res["final"] = str(_review.get("answer") or "")
                out_res.setdefault("stages", {})["review"] = {
                    "mode": "full_power_repair",
                    "chars": len(out_res["final"])}
        else:
            def _review_fn(_ans):
                _t = str(_ans or "")
                if not _t.strip():
                    return "复核未通过：答案为空"
                if output.looks_process(_t):
                    return "复核未通过：答案仍是过程性文本"
                if output.looks_placeholder(_t):
                    return "复核未通过：占位答案"
                if _rv_intent == "agent_loop" and not engine_result.get("ok"):
                    return "复核未通过：四层引擎未完成"
                return "复核通过"
            _review = review.review_and_repair(
                str(out_res.get("final") or ""), _review_fn, None,
                max_repairs=int((ctx or {}).get("review_repairs") or 0))
        out_res["review"] = _review
    except Exception as exc:  # noqa: BLE001
        out_res["review"] = {"negative": False, "review_repairs": 0,
                             "error": "%s: %s" % (type(exc).__name__, str(exc)[:160])}
    _set_layer(layers, "6", "executed" if out_res.get("final") else "error",
               summary="mode=" + str(out_res.get("mode") or "")
               + " chars=" + str(len(out_res.get("final") or ""))
               + " review=" + ("negative" if (out_res.get("review") or {}).get("negative")
                               else "pass"),
               events=events)

    # 输出前审计
    pre_out = audit.pre_output(out_res, engine_result, exec_plan)
    stage_reports["pre_output"] = pre_out
    ev({"type": "arch_audit", "stage": "pre_output", "title": pre_out["title"],
        "status": pre_out["status"], "passed": sum(
            1 for x in pre_out["checks"] if x.get("status") == "pass"),
        "checks": len(pre_out["checks"])})

    # L7 审计汇总（先填，post_output 在 _finish 里补）
    _set_layer(layers, "7", "executed",
               summary="五段审计：" + str(audit.aggregate(stage_reports).get("status")),
               events=events)

    # L8 staging / 审计 / 发布（在 _finish 内完成）
    return _finish(arch, layers, stage_reports, engine_result, out_res,
                   exec_plan, root_p, run_id, req, events, emit=emit,
                   ctx=ctx)


def run(task: str, ctx: dict = None, registry=None, root=None,
        emit=None, feedback=None) -> dict:
    """架构主流程 + 最外层安全网。

    任何未预期异常都降级到一次旧 dispatch；答案照常返回，
    arch.degraded=true，审计 warn，不制造 500。
    """
    try:
        return _run_impl(task, ctx, registry, root, emit, feedback)
    except Exception as exc:  # noqa: BLE001
        from dgtf_engine.sa import backend_dispatch as bd
        rid = contracts.sanitize_run_id((ctx or {}).get("run_id")
                                        or contracts.new_run_id())
        arch = contracts.new_arch(rid, str(task or ""))
        arch["layers"] = [contracts.layer_result(x, "skipped",
                                                 "pipeline_exception")
                          for x in contracts.LAYER_IDS]
        arch["degraded"] = True
        arch["status"] = "degraded"
        arch["error"] = "%s: %s" % (type(exc).__name__, str(exc)[:300])
        arch["audit"] = {"schema": contracts.AUDIT_SCHEMA, "status": "warn",
                         "checks": 0, "blocking": False}
        arch["external"] = external.default(arch)
        arch["publication"] = {"published": False, "blocked": True,
                               "dir": "", "files": [], "reason": "degraded"}
        arch["acceptance"] = {"status": "blocked", "replay_key": ""}
        try:
            p = bd.plan(str(task or ""), dict(ctx or {}), registry)
            out = bd.dispatch(str(task or ""), dict(ctx or {}), registry,
                              emit=emit, planned=p)
            arch["answer"] = str(out.get("answer") or "")
            arch["engine"] = {"name": "fallback_dispatch",
                              "ok": bool(out.get("ok")),
                              "backend": str(out.get("backend") or ""),
                              "stop_reason": str(out.get("stop_reason") or ""),
                              "attempts": list(out.get("attempts") or []),
                              "plan": dict(out.get("plan") or {})}
            arch["decision"] = contracts.decision_record(
                "error", "meta", "fallback_dispatch",
                list((out.get("plan") or {}).get("chain") or []),
                ["1", "all"], {}, [str(exc)[:200]], 0.0,
                plan=dict(out.get("plan") or {}))
            arch["stop_reason"] = str(out.get("stop_reason") or "degraded")
            result = view.to_dispatch_result(arch)
            result["ok"] = bool(out.get("ok"))
            result["answer"] = arch["answer"]
            result["backend"] = arch["engine"]["backend"]
            result["attempts"] = arch["engine"]["attempts"]
            result["plan"] = arch["engine"]["plan"]
            result["arch"] = arch
            return result
        except Exception as exc2:  # noqa: BLE001
            arch["answer"] = ""
            arch["stop_reason"] = "exception"
            arch["error"] = (arch.get("error", "") + " | fallback: "
                             + type(exc2).__name__ + ": " + str(exc2)[:200])
            result = view.to_dispatch_result(arch)
            result["ok"] = False
            result["answer"] = ""
            result["stop_reason"] = "exception"
            result["arch"] = arch
            return result


def _legacy_layers(run: dict) -> dict:
    layers = {}
    _set_layer(layers, "0", "legacy", "legacy_chain", "旧链未显式执行 L0；按同一原则补记录")
    _set_layer(layers, "1", "legacy", "legacy_chain", "旧链路线由 run.route/mode 提供")
    _set_layer(layers, "2", "executed", summary="请求/响应已存在")
    _set_layer(layers, "3", "legacy", "legacy_chain",
               "旧链编排：" + str(run.get("mode") or run.get("kind") or ""))
    rd = run.get("route_decision") or {}
    _set_layer(layers, "4", "executed" if rd else "legacy",
               "" if rd else "no_route_decision",
               "executor=" + str(rd.get("executor") or run.get("mode") or ""))
    _set_layer(layers, "5", "legacy", "legacy_chain",
               "旧链引擎：" + str(run.get("kind") or run.get("mode") or ""))
    _set_layer(layers, "6", "executed", summary="final chars="
               + str(len(str(run.get("final") or ""))))
    return layers


def wrap_terminal_run(run: dict, root=None) -> dict:
    """旧链终态补 11 层架构信封；不改变 final/status。"""
    r = dict(run or {})
    if r.get("arch") and isinstance(r.get("arch"), dict) and r["arch"].get("layers"):
        return dict(r["arch"])
    if not enabled():
        return {"schema": contracts.SCHEMA, "disabled": True,
                "legacy": True, "layers": [], "status": "skipped"}
    if str(r.get("status") or "") not in ("done", "error"):
        return dict(r.get("arch") or {})
    root_p = Path(root or contracts.default_root())
    run_id = contracts.sanitize_run_id(r.get("id") or contracts.new_run_id())
    task = str(r.get("task") or "")
    final = str(r.get("final") or "")
    arch = contracts.new_arch(run_id, task)
    arch["legacy"] = True
    arch["created_at"] = float(r.get("created") or time.time())
    arch["answer"] = final
    arch["stop_reason"] = str(r.get("stop_reason") or (
        "ok" if str(r.get("status")) == "done" else "error"))
    arch["decision"] = dict(r.get("route_decision") or {})
    layers = _legacy_layers(r)
    events = _EventList(None)
    events.append({"type": "arch_legacy", "run_id": run_id,
                   "mode": str(r.get("mode") or r.get("kind") or "")})
    req = {"task": task, "run_id": run_id, "root": str(root_p),
           "session_id": str(r.get("session_id") or ""),
           "permission": "workspace-write", "ctx": {},
           "attachments": [], "images": [], "history": []}
    pre = audit.pre_input(req, {})
    post = audit.post_input({"route": ["1", "all"], "engine": "backend_chain",
                             "decision": {"chain": []}, "budget": {},
                             "artifact_dir": str(publication.run_dir(root_p, run_id))})
    _legacy_meta = dict(r.get("meta") or {})
    if (not _legacy_meta.get("l6_accounting")
            and str(r.get("owner") or "") == "backend_dispatch"):
        _legacy_meta["l6_accounting"] = {"stats": True, "feedback": True}
    engine_result = engine_mod.engine_result(
        "legacy", ok=(str(r.get("status")) == "done"), answer=final,
        backend=str(r.get("backend") or ""),
        stop_reason=str(arch.get("stop_reason") or ""),
        attempts=list(r.get("attempts") or []),
        plan=dict(r.get("plan") or {}),
        # ★ [SA V0.16.13] App 短对话直调 dispatch 后再经 wrap_terminal_run
        #   补 legacy 信封：owner=backend_dispatch 表示真实尝试已由 dispatch
        #   记账，必须带接管标记，否则 trace_arch/record_arch 会再记一遍
        #   winner（n 翻倍、ms 被 0 拉低）。其他旧链仍按原路径记。
        meta=_legacy_meta,
        lanes=({"1": {"lane": "1", "status": "done", "output": final}}
               if final else {}))
    out_res = output.schedule(engine_result, mode="hybrid")
    run_rep = audit.runtime(engine_result, {"route": ["1", "all"],
                                            "budget": {}})
    run_rep["checks"].append({"id": "runtime.trace", "status": "warn",
                              "detail": "旧链无运行中 trace，runtime 段为后补"})
    run_rep["status"] = "warn"
    pre_out = audit.pre_output(out_res, engine_result, {"decision": {}})
    stage_reports = {"pre_input": pre, "post_input": post,
                     "runtime": run_rep, "pre_output": pre_out}
    for sid, rep in stage_reports.items():
        _audit_event(events, rep)
    _set_layer(layers, "7", "executed", summary="后补五段审计", events=events)
    exec_plan = {"request": req, "route": ["1", "all"],
                 "engine": "backend_chain", "decision": arch["decision"],
                 "budget": {}, "artifact_dir": str(publication.run_dir(root_p, run_id))}
    finished = _finish(arch, layers, stage_reports, engine_result, out_res,
                       exec_plan, root_p, run_id, req, events,
                       emit=None, stage_info=None)
    return dict((finished or {}).get("arch") or arch)
