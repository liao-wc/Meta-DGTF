# -*- coding: utf-8 -*-
"""V2 standalone 运行器（B 收口）。

完全不实例化 MetaDGTF / V1 preflight / V1 layer runner：
V2LLM → V2ExecutionPlane → V2StandaloneLayerExecutor → V2AnswerComposer → pack/md。
"""
from __future__ import annotations

import json
import os
import re
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _safe_name(q: str, n: int = 20) -> str:
    s = "".join(c for c in str(q or "") if c not in r'\/:*?"<>|').strip()
    return s[:n] or "run"


def _markdown(doc: dict, template: str = "legacy") -> str:
    q = doc.get("question") or ""
    a = ((doc.get("quality") or {}).get("answer_summary") or {}).get("answer") or ""
    # 旧 V2 产物模板：答案 → 四层读数 → 质量，不插入 ### 层标题。
    if str(template or "legacy").lower() in ("legacy", "old", "v1"):
        lines = ["# Meta-DGTF V2 standalone", "", "**问题**：" + q, "",
                 "**执行平面**：v2 standalone", "**层顺序**：" +
                 " → ".join((doc.get("v2_execution") or {}).get("order") or []), "",
                 "## 答案", "", a, "", "## 四层读数", ""]
        for _e in ("0", "1", "both", "all"):
            _v = (doc.get("views") or {}).get(_e)
            if isinstance(_v, dict):
                lines.append("- %s：%s" % (
                    _e, str(_v.get("rendered") or _v.get("collision") or "")[:300]))
        lines += ["", "## 质量", "",
                  "- answer_quality：" + str((doc.get("quality") or {}).get("answer_quality")),
                  "- answer_ready：" + str((doc.get("quality") or {}).get("answer_ready")),
                  "- 说明：V2 composer 组装，未做外部事实核验。"]
        return "\n".join(lines) + "\n"
    lines = ["# Meta-DGTF V2 standalone", "", "**问题**：" + q, "",
             "**执行平面**：v2 standalone", "**层顺序**：" +
             " → ".join((doc.get("v2_execution") or {}).get("order") or []), "",
             "## 答案", "", a, ""]
    labels = (("0", "修行"), ("1", "研究"), ("both", "对撞"), ("all", "元"))
    for e, label in labels:
        v = (doc.get("views") or {}).get(e)
        lines += ["### %s层" % label, ""]
        if not isinstance(v, dict):
            lines += ["（未运行）", ""]
            continue
        txt = str(v.get("manifest") or v.get("rendered") or
                  v.get("collision") or v.get("meta_closure") or "")[:1800]
        if txt:
            lines += [txt, ""]
        cands = v.get("candidates") or []
        if isinstance(cands, list) and cands:
            lines += ["- 圈数：%s" % v.get("rounds_run"), ""]
            for c in cands[:12]:
                if isinstance(c, dict):
                    lines.append("- %s" % str(c.get("desc") or c.get("answer") or
                                             c.get("question") or c)[:300])
            lines.append("")
    lines += ["## 四层读数", ""]
    for e in ("0", "1", "both", "all"):
        v = (doc.get("views") or {}).get(e)
        if isinstance(v, dict):
            lines.append("- %s：%s" % (e, str(v.get("rendered") or v.get("collision") or "")[:300]))
    lines += ["", "## 质量", "",
              "- answer_quality：" + str((doc.get("quality") or {}).get("answer_quality")),
              "- answer_ready：" + str((doc.get("quality") or {}).get("answer_ready")),
              "- 说明：V2 composer 组装，未做外部事实核验。"]
    return "\n".join(lines) + "\n"


def run(question: str, cfg: dict, *, run_id: str = "") -> dict:
    from dgtf_v2.execution_plane import (V2AnswerComposer, V2ExecutionPlane,
                                         V2RunPlan, V2StandaloneLayerExecutor)
    from dgtf_v2.runtime import V2LLM, V2WebClient
    q = str(question or "").strip()
    if not q:
        raise ValueError("空题不跑")
    rid = str(run_id or datetime.now().strftime("%Y%m%d_%H%M%S"))
    llm = V2LLM(cfg, ROOT, thinking=str(cfg.get("_v2_thinking") or "disabled"))
    web = V2WebClient(cfg, llm, ROOT)
    # 自动模式：输入驱动 plan（V2 mode_fusion）用于圈数/模式记录。
    try:
        from dgtf_v2.standalone_caps import auto_plan as _auto_plan
        _auto = _auto_plan(q, cfg)
    except Exception:  # noqa: BLE001
        _auto = {}
    _explicit_rounds = bool(str(cfg.get("_v2_rounds") or "").strip())
    _rounds_hint = 1
    try:
        _rh = str(((_auto.get("config") or {}).get("rounds_hint") or "")).strip()
        if _rh:
            _rounds_hint = max(1, min(4, int(_rh)))
    except Exception:  # noqa: BLE001
        _rounds_hint = 1
    _cli_rounds = str(cfg.get("_v2_rounds") or "").strip()
    _rounds_map = {}
    if _cli_rounds:
        try:
            _pairs = re.findall(r"(0|1|both|all)\s*[:=]\s*(\d+)", _cli_rounds)
            for _e, _n in _pairs:
                _rounds_map[str(_e)] = max(1, min(6, int(_n)))
            _nums = [int(x) for x in re.findall(r"\d+", _cli_rounds)]
            if _nums:
                _rounds_hint = max(1, min(6, max(_nums)))
        except Exception:  # noqa: BLE001
            _rounds_map = {}
    # 视觉：V2 原生 vision_input 预检（路径/URL 由 vision_input 处理）。
    _images = cfg.get("_images") if isinstance(cfg.get("_images"), list) else []
    _vision_text = ""
    if _images:
        try:
            from dgtf_v2.vision_input import describe as _vdesc
            _vision_text = _vdesc(llm, _images, q)
            if _vision_text:
                evidence_text = "【视觉预检】\n" + _vision_text[:3000]
        except Exception:  # noqa: BLE001
            _vision_text = ""
    # 模型原生 tool_calls 循环（search/fetch）；失败不阻断规则预检。
    _tool_run = {"content": "", "trace": [], "used": False}
    try:
        from dgtf_v2.runtime import V2ToolAgent
        _tool_run = V2ToolAgent(llm, web).run(q, max_turns=2)
    except Exception as _te:  # noqa: BLE001
        _tool_run = {"content": "", "trace": [], "used": False,
                     "error": "%s: %s" % (type(_te).__name__, _te)}
    hits = []
    fact_card = None
    fact_hint = ""
    evidence_text = ""
    queries = []
    if getattr(web, "enabled", False):
        try:
            from dgtf_v2.fact_flow import extract_queries, build_fact_card
            from dgtf_v2.evidence import (from_search_hits, dedup_evidence,
                                          apply_budget, EvidenceBudget,
                                          EvidenceReport)
            queries = list(extract_queries(q) or [])[:2]
            for _q in queries:
                _h, _ = web.search(_q, max_n=6)
                hits.extend(_h or [])
            # 官方 Fetch：抓首条命中正文，补证据（失败不阻断）。
            try:
                if hits and bool((cfg.get("web_search") or {}).get("fetch", True)):
                    _pg = web.fetch(str(hits[0].get("url") or ""))
                    if _pg.get("content"):
                        hits.insert(0, {
                            "claim": str(_pg["content"])[:4000],
                            "title": _pg.get("title") or hits[0].get("title") or "",
                            "url": hits[0].get("url") or "",
                            "source": hits[0].get("url") or "",
                            "date": "", "authority": hits[0].get("authority", 3),
                            "tier": hits[0].get("tier", 3),
                            "kind": "fetch"})
            except Exception:  # noqa: BLE001
                pass
            evs = from_search_hits(hits)
            evs, _ = dedup_evidence(evs)
            evs, _ = apply_budget(evs, EvidenceBudget())
            report = EvidenceReport(
                question=q, queries=queries, searches=web.calls,
                items=list(evs),
                official_count=sum(1 for e in evs if getattr(e, "official", False)),
                domains=sorted({getattr(e, "domain", "") for e in evs if getattr(e, "domain", "")}))
            fact_card = build_fact_card(q, report)
            if fact_card is not None:
                fact_hint = str(getattr(fact_card, "answer", "") or "")
                evidence_text = "\n".join(
                    "- %s %s" % (getattr(e, "url", ""), str(getattr(e, "claim", ""))[:300])
                    for e in list(evs)[:8])
        except Exception as _we:  # noqa: BLE001
            evidence_text = ""
            fact_hint = ""
            fact_card = None
    if _tool_run.get("content"):
        evidence_text = (evidence_text + "\n【工具代理结论】\n" +
                         str(_tool_run["content"])[:3000]).strip()
    try:
        from dgtf_v2.v2_playbook import inject as _pb_inject
        _pb = _pb_inject(q)
        if _pb:
            evidence_text = (evidence_text + "\n" + _pb).strip()
    except Exception:  # noqa: BLE001
        _pb = ""
    _route_raw = str(cfg.get("_v2_route") or "").strip()
    _route = [x.strip() for x in re.split(r"[,，\s]+", _route_raw)
              if x.strip() in ("0", "1", "both", "all")]
    order = _route or ["1", "0", "1", "both", "all"]
    try:
        from dgtf_v2.layer_state_machine import LayerScheduler
        _acts = cfg.get("actions") or {}
        ls = LayerScheduler(q, order, enforce=True,
                            entry_policy=str(_acts.get("traversal_policy") or "dialectic"),
                            auto_jump=True)
    except Exception:  # noqa: BLE001
        ls = None
    plan = V2RunPlan(question=q, order=order,
                     rounds={e: int(_rounds_map.get(e, _rounds_hint))
                             for e in dict.fromkeys(order)},
                     stop="four_layers_done", policy="dialectic")
    _resume = {}
    _resume_rounds = {}
    _resume_round_data = {}
    _resume_path = str(cfg.get("_resume_ckpt") or "")
    if _resume_path:
        try:
            _rd = json.loads(Path(_resume_path).read_text(encoding="utf-8"))
            if str(_rd.get("question") or "") == q and isinstance(_rd.get("views"), dict):
                _resume = _rd["views"]
                doc_resume_hint = {"path": _resume_path, "reused_layers": list(_resume)}
            if str(_rd.get("question") or "") == q and isinstance(_rd.get("round_state"), dict):
                for _e, _st in _rd["round_state"].items():
                    if isinstance(_st, dict):
                        _resume_rounds[str(_e)] = int(_st.get("rounds_done") or 0)
                        _resume_round_data[str(_e)] = dict(_st.get("data") or {})
        except Exception:  # noqa: BLE001
            _resume = {}
    _v2cfg = ((cfg.get("scheduler") or {}).get("v2") or {})
    _use_v1_prompts = str(_v2cfg.get("v1_prompts", "true")).strip().lower() not in (
        "0", "off", "false", "no", "disabled")
    _guard_retry = str(_v2cfg.get("prompt_retry", "true")).strip().lower() not in (
        "0", "off", "false", "no", "disabled")
    _prompt_chain = str(_v2cfg.get("prompt_chain", "true")).strip().lower() not in (
        "0", "off", "false", "no", "disabled")
    _layer_internal = str(_v2cfg.get("layer_internal", "true")).strip().lower() not in (
        "0", "off", "false", "no", "disabled")
    _executor = V2StandaloneLayerExecutor(
        llm, use_v1_prompts=_use_v1_prompts, guard_retry=_guard_retry,
        prompt_chain=_prompt_chain, layer_internal=_layer_internal)
    _auto_adjustments = []
    _ck_dir = ROOT / "dgtf_memory" / "v2_ckpt"
    _ck_dir.mkdir(parents=True, exist_ok=True)
    _ck_path = _ck_dir / (rid + ".json")
    _done_views = dict(_resume)
    _round_state = {}

    def _write_layer_ckpt():
        try:
            _ck_path.write_text(json.dumps({
                "schema": "dgtf.v2_layer_ckpt.v1", "id": rid,
                "question": q, "order": list(plan.order),
                "rounds": dict(plan.rounds),
                "views": dict(_done_views),
                "completed": list(_done_views.keys()),
                "round_state": dict(_round_state),
                "saved_at": datetime.now().astimezone().isoformat(timespec="seconds"),
            }, ensure_ascii=False, indent=1), encoding="utf-8")
        except Exception:  # noqa: BLE001
            pass

    _APP_LABEL = {"0": "修行", "1": "研究", "both": "对撞", "all": "元"}

    def _on_layer_start(entry, total):
        print("【%s】%s DGTF（V2 · %d 圈）" % (
            entry, _APP_LABEL.get(entry, entry), int(total)), flush=True)

    def _on_round_start(entry, r, total):
        print("━━━ %s · 第 %d/%d 圈 · V2 ━━━" % (
            _APP_LABEL.get(entry, entry), int(r), int(total)), flush=True)

    def _on_round(entry, r, data):
        _round_state[entry] = {"rounds_done": int(r), "data": dict(data or {})}
        _write_layer_ckpt()
        _n = 0
        for _k in ("candidates", "answer_set", "threads", "amps"):
            _v = data.get(_k) if isinstance(data, dict) else None
            if isinstance(_v, list):
                _n += len(_v)
        print("   ✓ %s 第 %d 圈完成 | 元素 %d" % (
            _APP_LABEL.get(entry, entry), int(r), _n), flush=True)
        # 旧显示逻辑会展示视角/候选/张力；V2 把合并后的本圈数据还原成日志行。
        try:
            _per = list((data or {}).get("_perspectives") or [])
            if _per:
                print("   💧 视角：" + " / ".join(str(x) for x in _per), flush=True)
            if entry == "0":
                for _c in list(data.get("candidates") or [])[:5]:
                    if isinstance(_c, dict):
                        print("   - [%s] %s" % (_c.get("kind") or "concept",
                                                str(_c.get("desc") or "")[:180]), flush=True)
            elif entry == "1":
                for _a in list(data.get("answer_set") or [])[:4]:
                    if isinstance(_a, dict):
                        print("   - [%s/%s] %s" % (
                            _a.get("id") or "Q", _a.get("label") or "partial",
                            str(_a.get("answer") or "")[:220]), flush=True)
            elif entry == "both":
                for _t in list(data.get("tension_set") or [])[:3]:
                    if isinstance(_t, dict):
                        print("   - 张力：%s ↔ %s" % (
                            str(_t.get("claim_a") or _t.get("a") or "")[:120],
                            str(_t.get("claim_b") or _t.get("b") or "")[:120]), flush=True)
            elif entry == "all":
                _cl = data.get("closure") if isinstance(data.get("closure"), dict) else {}
                if _cl.get("decision"):
                    print("   - 元决策：" + str(_cl.get("decision"))[:240], flush=True)
        except Exception:  # noqa: BLE001
            pass
        try:
            _j = (data or {}).get("_dual_judge") or {}
            if _j.get("judgments") or _j.get("hit"):
                print("   🔮 对偶判断：hit %s/%s" % (
                    _j.get("hit"), _j.get("n")), flush=True)
            _sc = (data or {}).get("_self_check") or {}
            if _sc.get("verdict"):
                print("   🧠 自省：%s | %s" % (
                    _sc.get("verdict"),
                    "；".join(str(x)[:80] for x in (_sc.get("issues") or [])[:2])), flush=True)
        except Exception:  # noqa: BLE001
            pass
        # App 运行台按 [tok] 行读 token；V2 每次 LLM 后必须给累计值。
        # App 原显示逻辑会展示层内正文行；给 2 行摘要，避免只看到“完成”。
        try:
            _txt = str((data or {}).get("rendered") or
                       (data or {}).get("synthesis") or
                       str(((data or {}).get("closure") or {}).get("decision") or ""))
            for _line in [x.strip() for x in _txt.splitlines() if x.strip()][:2]:
                print("   🔥 │ " + _line[:300], flush=True)
        except Exception:  # noqa: BLE001
            pass
        print("[tok] calls=%d tokens=%d" % (
            int(getattr(llm, "total_calls", 0)),
            int(getattr(llm, "total_tokens", 0))), flush=True)

    def _on_layer(entry, results, plan_obj):
        # 自动模式运行期逐项调整：预算/进度/质量代理
        try:
            if _explicit_rounds:
                _auto_adjustments.append({"layer": entry, "action": "keep",
                                          "reason": "explicit_rounds"})
                raise StopIteration
            from dgtf_v2.mode_fusion import dynamic_adjust
            _prog = {
                "quality_proxy": min(1.0, len(results) / 4.0),
                "layers_done": len(results), "layers_total": len(plan_obj.order),
                "tokens_used": int(llm.total_tokens),
                "token_budget": int(cfg.get("max_tokens") or 0),
            }
            _adj = dynamic_adjust(_auto, _prog)
            _patch = dict(_adj.get("patch") or {})
            if _patch:
                if _patch.get("web") is False:
                    web.enabled = False
                if _patch.get("cap_rounds"):
                    for _e in plan_obj.order:
                        if _e not in results:
                            plan_obj.rounds[_e] = 1
                if _patch.get("rounds_extra"):
                    for _e in plan_obj.order:
                        if _e not in results:
                            plan_obj.rounds[_e] = max(1, int(plan_obj.rounds.get(_e, 1)) + 1)
            _auto_adjustments.append({"layer": entry, "action": _adj.get("action"),
                                      "reason": str(_adj.get("reason") or "")[:300],
                                      "patch": _patch})
        except Exception:  # noqa: BLE001
            pass
        # 圈边界检查点：层完成后标记，半层轮次由 _on_round 保存
        try:
            _done_views[entry] = results.get(entry)
            _round_state.pop(entry, None)
            _write_layer_ckpt()
        except Exception:  # noqa: BLE001
            pass
        try:
            _v = results.get(entry) or {}
            print("   ✅ %s层完成 | 圈 %s | 候选 %s | 证据 %s" % (
                _APP_LABEL.get(entry, entry), _v.get("rounds_run"),
                len(_v.get("candidates") or []),
                len((_v.get("provenance") or []))), flush=True)
            print("[tok] calls=%d tokens=%d" % (
                int(getattr(llm, "total_calls", 0)),
                int(getattr(llm, "total_tokens", 0))), flush=True)
        except Exception:  # noqa: BLE001
            pass

    _round_auto_adjustments = []

    def _round_after(entry, r, target, one, agg, results):
        if _explicit_rounds:
            return {"action": "continue" if r < target else "stop",
                    "next_rounds": target}
        try:
            from dgtf_v2.mode_fusion import dynamic_adjust
            _prog = {
                "quality_proxy": min(1.0, len(results) / 4.0),
                "layers_done": len(results), "layers_total": len(plan.order),
                "tokens_used": int(llm.total_tokens),
                "token_budget": int(cfg.get("max_tokens") or 0),
                "round": int(r), "round_target": int(target),
            }
            _adj = dynamic_adjust(_auto, _prog)
            _patch = dict(_adj.get("patch") or {})
            _rec = {"layer": entry, "round": int(r),
                    "action": _adj.get("action"),
                    "reason": str(_adj.get("reason") or "")[:300],
                    "patch": _patch}
            _round_auto_adjustments.append(_rec)
            if _patch.get("web") is False:
                web.enabled = False
            if _patch.get("cap_rounds"):
                return {"action": "stop", "reason": "auto_cap_rounds"}
            if _patch.get("rounds_extra"):
                # 圈级只允许 cap/stop；加圈在下一层进入前处理。
                return {"action": "continue", "next_rounds": int(target)}
        except Exception:  # noqa: BLE001
            pass
        return {"action": "continue" if r < target else "stop",
                "next_rounds": target}

    from dgtf_v2.execution_plane import RoundScheduler as _RoundScheduler
    _rs = _RoundScheduler(after_hook=_round_after)
    plane = V2ExecutionPlane(_executor, layer_scheduler=ls, on_layer=_on_layer,
                             round_scheduler=_rs, on_round=_on_round,
                             on_layer_start=_on_layer_start,
                             on_round_start=_on_round_start)
    out = plane.run(plan, ctx_extra={"evidence_text": evidence_text,
                                    "fact_hint": fact_hint,
                                    "images": _images},
                    initial_results=_resume,
                    initial_round_state={e: {"rounds_done": _resume_rounds.get(e, 0),
                                             "data": _resume_round_data.get(e, {})}
                                         for e in set(_resume_rounds)})
    views = dict(out.results)
    try:
        _p1 = _executor.pools.setdefault("1", {})
        _web_rows = []
        for _i, _h in enumerate(hits, 1):
            _row = dict(_h)
            _row.setdefault("id", "W%d" % _i)
            _row.setdefault("used_as", "evidence")
            _web_rows.append(_row)
        _p1["web_results"] = _web_rows
    except Exception:  # noqa: BLE001
        pass
    composed = V2AnswerComposer().compose(q, views, policy="dialectic")
    qobj = {
        "flags": [],
        "flags_normalized": True,
        "answer_ready": False,
        "answer_quality": "unverified",
        "answer_ready_reason": "V2 standalone：已组装，未做外部事实核验",
        "answer_source": "v2_composer",
        "answer_status": "v2_composed_unverified",
        "answer_summary": {
            "answer": composed["answer"],
            "answer_ready": False,
            "answer_quality": "unverified",
            "answer_source": "v2_composer",
            "answer_status": "v2_composed_unverified",
            "answer_contract": composed.get("answer_audit") or {},
        },
        "coverage": None,
        "coverage_basis": "unmeasured",
    }
    try:
        _cov = (composed.get("answer_audit") or {}).get("coverage")
        if isinstance(_cov, (int, float)):
            qobj["coverage"] = round(float(_cov), 4)
            qobj["coverage_basis"] = "answer_contract"
    except Exception:  # noqa: BLE001
        pass
    doc = {
        "id": rid,
        "run_id": rid,
        "question": q,
        "route": list(dict.fromkeys(order)),
        "rounds": dict(plan.rounds),
        "execution_plane": "v2",
        "resume": _resume,
        "v2_execution": {
            "schema": out.schema, "execution_plane": "v2",
            "order": list(out.order), "rounds": dict(out.rounds),
            "stop": out.stop, "policy": out.policy,
            "layer_executor": "v2_standalone",
            "rounds_done": dict(getattr(out, "rounds_done", {}) or {}),
            "rounds_target": dict(getattr(out, "rounds_target", {}) or {}),
            "round_scheduler": "v2_plane_round_scheduler",
            "prompt_mode": ("v2_prompt_port" if _use_v1_prompts
                            else "v2_short"),
            "prompt_domain": (__import__("dgtf_v2.v2_prompt_port",
                                         fromlist=["detect_domain"]).detect_domain(q)
                              if _use_v1_prompts else ""),
            "prompt_retry": bool(_guard_retry),
            "prompt_chain": bool(_prompt_chain),
            "layer_internal": bool(_layer_internal),
            "note": "B closure: V2 standalone runner; no V1 engine/preflight/layer runner",
        },
        "views": views,
        "pools": dict(getattr(_executor, "pools", {}) or {}),
        "quality": qobj,
        "answer_summary": dict(qobj["answer_summary"]),
        "answer_source": "v2_composer",
        "answer_status": "v2_composed_unverified",
        "v2_answer": composed,
        "prompt_port": {"mode": ("v2_prompt_port" if _use_v1_prompts
                                 else "v2_short"), "version": "dgtf.v2_prompt_port.v1"},
        "route_answer_audit": composed.get("answer_audit") or {},
        "route_answer_contract": {},
        "llm_calls": int(llm.total_calls),
        "llm_tokens": int(llm.total_tokens),
        "api_usage": dict(llm.api_usage, prompt_tokens=llm.prompt_tokens,
                          completion_tokens=llm.completion_tokens,
                          total_tokens=llm.total_tokens),
        "question_hash": __import__("hashlib").sha256(
            q.encode("utf-8")).hexdigest()[:16],
        "provenance": {"engine_version": "V2.4.1", "run_id": rid,
                       "python": os.sys.version.split()[0],
                       "execution_plane": "v2_standalone"},
        "created_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "external_evidence": list(hits)[:20],
        "retrieval": {"queries": list(queries),
                      "urls": [str(h.get("url") or "") for h in hits if h.get("url")][:20]},
        "vision": {"images": list(_images), "description": _vision_text},
        "auto_mode": _auto,
        "auto_adjustments": list(_auto_adjustments),
        "auto_round_adjustments": list(_round_auto_adjustments),
        "tool_trace": list(_tool_run.get("trace") or []),
        "tool_agent_content": str(_tool_run.get("content") or "")[:3000],
        "web_usage": {"search_calls": int(getattr(web, "calls", 0) or 0),
                      "fetch_calls": int(getattr(web, "fetch_calls", 0) or 0),
                      "fails": int(getattr(web, "fails", 0) or 0)},
    }
    try:
        _fc = fact_card
        if _fc is not None:
            doc["fact_card"] = (_fc.to_dict() if hasattr(_fc, "to_dict")
                                else getattr(_fc, "__dict__", {}))
        elif queries:
            doc["fact_card"] = {"status": "unavailable", "queries": queries}
    except Exception:  # noqa: BLE001
        doc["fact_card"] = {"status": "unavailable"}
    try:
        from dgtf_v2.task_profile import infer as _tp_infer
        doc["task_profile"] = _tp_infer(q)
    except Exception:  # noqa: BLE001
        doc["task_profile"] = {}
    try:
        _tp0 = doc.get("task_profile") or {}
        doc["decision_trace"] = {
            "question_type": str(_tp0.get("scenario") or _tp0.get("question_type") or ""),
            "fact_card": doc.get("fact_card") or {},
            "answer_ready": False,
            "answer_quality": "unverified",
        }
        doc["fact_contract"] = {"layers": {
            e: {"ok": True} for e in ("0", "1", "both", "all")}}
    except Exception:  # noqa: BLE001
        pass
    try:
        from dgtf_v2.quality_definition import audit_answer as _qa
        doc["quality"]["answer_contract"] = _qa(
            doc.get("task_profile") or {}, composed["answer"], "dialectic")
    except Exception:  # noqa: BLE001
        pass
    try:
        from dgtf_v2.process_ledger import build_ledger
        doc["process_ledger"] = build_ledger(doc)
    except Exception as _ple:  # noqa: BLE001
        doc["process_ledger"] = {"error": "%s: %s" % (type(_ple).__name__, _ple)}
    try:
        from dgtf_v2.answer_hierarchy import build as _ah_build
        doc["answer_hierarchy"] = _ah_build(doc)
    except Exception:  # noqa: BLE001
        pass
    try:
        from dgtf_v2.output_scheduler import dispatch as _odisp
        doc["output_schedule"] = _odisp({**doc, "quality": doc.get("quality") or {}},
                                        "hybrid")
        doc["output_scheduler_mode"] = "hybrid"
    except Exception:  # noqa: BLE001
        pass
    try:
        _fc_gaps = list(((doc.get("fact_card") or {}).get("gaps")) or [])
        _qflags = doc.setdefault("quality", {}).setdefault("flags", [])
        for _g in _fc_gaps:
            if str(_g) not in _qflags:
                _qflags.append(str(_g))
        doc["quality"]["flags_normalized"] = True
    except Exception:  # noqa: BLE001
        pass
    try:
        from dgtf_v2.standalone_caps import apply as _apply_caps
        _apply_caps(doc, cfg)
        from dgtf_v2.v2_playbook import learn as _pb_learn
        doc["playbook"] = _pb_learn(q, doc)
    except Exception as _cap_e:  # noqa: BLE001
        doc["capabilities_error"] = "%s: %s" % (type(_cap_e).__name__, _cap_e)
    except Exception as _cap_e:  # noqa: BLE001
        doc["capabilities_error"] = "%s: %s" % (type(_cap_e).__name__, _cap_e)
    out_dir = Path(str((cfg.get("output") or {}).get("save_dir") or "outputs"))
    if not out_dir.is_absolute():
        out_dir = ROOT / out_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    base = "%s_%s" % (stamp, _safe_name(q))
    (out_dir / (base + ".packed.json")).write_text(
        json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
    _md_template = str((((cfg.get("scheduler") or {}).get("v2") or {})
                        .get("md_template") or "legacy")).lower()
    (out_dir / (base + ".md")).write_text(
        _markdown(doc, _md_template), encoding="utf-8")
    doc["_saved_base"] = base
    return doc


def run_cli(question: str, cfg: dict, args=None) -> int:
    rid = str(getattr(args, "run_id", "") or "") if args is not None else ""
    doc = run(question, cfg, run_id=rid)
    print("完成 | %d 次 LLM | %d tokens" % (doc["llm_calls"], doc["llm_tokens"]))
    print("📁 已保存: %s.packed.json" % doc["_saved_base"])
    return 0
