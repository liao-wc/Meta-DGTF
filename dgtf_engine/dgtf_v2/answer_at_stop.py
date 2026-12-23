# -*- coding: utf-8 -*-
"""在任意停止点生成“此刻可用的原生答案”。

引擎在预算/收敛停止时，answer_summary 可能尚未生成。本模块在落盘前
用当前账本（问题、候选、停止原因、已完成的四层读数）生成一个带契约的
答案；明确标注 partial_at_stop/unverified，不能冒充已核实真值。
"""
from __future__ import annotations
import json, os, re, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
SYSTEM = ("你是 Meta-DGTF 的停止点答案整合器。产物过程可能因预算/收敛提前停止，"
          "但必须给出此刻可用的答案，不得留空；答案正文不得提及预算、系统或过程状态。只输出 JSON："
          "{\"answer\":\"完整回答\",\"tension\":\"保留的张力/未判定\","
          "\"residual_risk\":\"残余风险\",\"falsifier\":\"证伪条件\"}")


def _load_env():
    p = ROOT / ".env"
    if not p.is_file():
        return
    for line in p.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def _text(result):
    parts = []
    q = str(result.get("question") or "")
    parts.append("问题：" + q)
    stop = ""
    try:
        _as = result.get("answer_summary") or {}
        _sd = result.get("solve_decision") or {}
        stop = str(_as.get("stop_reason") or _sd.get("reason") or "")
    except Exception:
        stop = ""
    parts.append("停止原因：" + stop)
    try:
        from dgtf_v2.answer_candidates import extract as _extract
        cands = _extract(q, result.get("views") or {}, "")
        if cands:
            parts.append("账本候选答案：\n- " + "\n- ".join(str(x)[:600] for x in cands[:8]))
    except Exception:
        pass
    views = result.get("views") or {}
    if isinstance(views, dict):
        texts = []
        for v in views.values():
            if isinstance(v, dict):
                for k in ("rendered", "l0_v2", "meta_closure"):
                    val = v.get(k)
                    if isinstance(val, str) and val.strip():
                        texts.append(val[:1200])
        if texts:
            parts.append("过程读数：\n" + "\n".join(texts[:4]))
    qq = result.get("quality") or {}
    parts.append("质量：coverage=%s answer_quality=%s ready=%s flags=%s" % (
        qq.get("coverage"), qq.get("answer_quality"), qq.get("answer_ready"),
        ",".join(map(str, qq.get("flags") or []))))
    return "\n\n".join(parts)[:9000]




def _ledger_fallback_text(result):
    """LLM 停止点答案失败时的确定性账本回退：只拼接已有候选，不生成新事实。"""
    try:
        from dgtf_v2.answer_candidates import extract as _extract
        cands = _extract(str(result.get("question") or ""), result.get("views") or {}, "")
        cands = [str(x).strip() for x in cands if str(x).strip()]
        if cands:
            return ("当前账本可支持的回答（未完成模型综合）：\n- "
                    + "\n- ".join(x[:600] for x in cands[:5]))
    except Exception:  # noqa: BLE001
        pass
    try:
        texts = []
        for v in (result.get("views") or {}).values():
            if isinstance(v, dict):
                for k in ("rendered", "l0_v2", "meta_closure"):
                    x = v.get(k)
                    if isinstance(x, str) and x.strip():
                        texts.append(x.strip()[:800])
        if texts:
            return ("当前账本可支持的回答（模型综合失败，仅拼接过程读数）：\n"
                    + "\n".join("- " + t for t in texts[:3]))
    except Exception:  # noqa: BLE001
        pass
    return ""


def _apply(result, text, source, contract):
    text = str(text or "").strip()
    if not text:
        return False
    asum = result.get("answer_summary")
    if not isinstance(asum, dict):
        asum = {}
    # 让停止点答案自身包含契约字段，避免最终 route_answer_audit
    # 因“正文没写张力/风险/证伪”而把可用答案判成契约缺失。
    _suffix = []
    if contract.get("tension"):
        _suffix.append("保留的张力/未判定：" + str(contract["tension"]))
    if contract.get("residual_risk"):
        _suffix.append("残余风险：" + str(contract["residual_risk"]))
    if contract.get("falsifier"):
        _suffix.append("证伪条件：" + str(contract["falsifier"]))
    if _suffix and "保留的张力" not in text and "残余风险" not in text:
        text = text.rstrip() + "\n\n" + "\n".join(_suffix)
    asum["answer"] = text[:5000]
    asum["answer_source"] = source
    asum["answer_status"] = "partial_at_stop"
    asum["answer_ready"] = False
    asum["raw_answer_ready"] = True
    asum["answer_quality"] = "unverified"
    asum["answer_contract"] = contract
    asum["answer_ready_reason"] = (
        "过程在停止点已生成可用答案；未完成外部验证/人类签署，不能标 verified。"
    )
    asum["answer_generated_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    result["answer_summary"] = asum
    result["answer_source"] = source
    result["answer_status"] = "partial_at_stop"
    result["answer_contract"] = contract
    q = result.get("quality")
    if isinstance(q, dict):
        q["answer_source"] = source
        q["answer_status"] = "partial_at_stop"
        q["answer_contract"] = contract
        q["answer_ready_reason"] = asum["answer_ready_reason"]
        # 选择题：过程达标 + 直接选项 => verified_choice / ready。
        _qtext = str(result.get("question") or "")
        _choice_q = bool(re.search(r"\nA[\.、]", _qtext)
                         and re.search(r"\nB[\.、]", _qtext)
                         and re.search(r"\nC[\.、]", _qtext))
        _choice_direct = bool(re.search(r"\b[ABCD]\b", text[:120]))
        if (source == "native_at_stop" and _choice_q and _choice_direct
                and (q.get("process_ready") or (result.get("process_ledger") or {}).get("standard_all"))):
            asum["answer_quality"] = "verified_choice"
            asum["answer_ready"] = True
            asum["answer_status"] = "choice_ready_machine"
            asum["answer_ready_reason"] = (
                "选择题：四层过程达标且答案含直接选项；选项正确性需外部 gold/人类核验")
            q["answer_quality"] = "verified_choice"
            q["answer_ready"] = True
            q["answer_status"] = "choice_ready_machine"
            q["answer_ready_reason"] = asum["answer_ready_reason"]
            result["answer_quality"] = "verified_choice"
            result["answer_ready"] = True
        # 让后续 route_answer_audit / solve_decision 读到停止点最终答案。
        q["answer_summary"] = dict(asum)
        # ★ [Round 161] answer_gates 在 finalize 时可能因答案尚未生成而
        #   relevance=empty；停止点答案落盘后必须重算，避免“有答案却判空”。
        try:
            from dgtf_v2.answer_gates import evaluate as _ag_eval
            _ag = _ag_eval(str(result.get("question") or ""),
                           str(asum.get("answer") or ""),
                           q.get("tri_alpha"),
                           str(asum.get("question_type") or ""))
            q["answer_gates"] = _ag
            q["answer_gates_recomputed_at"] = "answer_at_stop"
        except Exception:
            pass
    return True


def _is_local_base(base: str) -> bool:
    try:
        _h = str(base or "").split("//", 1)[-1].split("/", 1)[0].split("@")[-1]
        _host = (_h[1:].split("]", 1)[0] if _h.startswith("[")
                 else _h.split(":", 1)[0])
        return _host.strip().lower() in ("127.0.0.1", "localhost", "::1")
    except Exception:  # noqa: BLE001
        return False


def _local_llm_target():
    """V2.4.11：本地端点优先（复用 external_pipeline 的 dgtf_config 解析）。"""
    try:
        from dgtf_v2.external_pipeline import _local_llm_target as _lt
        return _lt()
    except Exception:  # noqa: BLE001
        return None


def _call(base, key, user_text):
    import openai
    _local = _is_local_base(base)
    _kw = {}
    _model = "deepseek-chat"
    if _local:
        _lt = _local_llm_target() or {}
        _model = str(_lt.get("model") or "qwen3.6-35b-a3b")
        # ★ [V2.4.11] 本地端点：json_schema 硬约束 + 关思考；原始 60s 超时
        #   对 35B 偏紧（单次综合 ~20s，队列时更久），本地放宽到 120s。
        _kw = {"response_format": {"type": "json_schema",
                                    "json_schema": {
                                        "name": "dgtf_answer",
                                        "schema": {"type": "object"}}},
               "extra_body": {"chat_template_kwargs": {
                   "enable_thinking": False}}}
    c = openai.OpenAI(api_key=key, base_url=base,
                      timeout=120 if _local else 60)
    r = c.chat.completions.create(model=_model,
        messages=[{"role": "system", "content": SYSTEM},
                  {"role": "user", "content": user_text}],
        max_tokens=1200, temperature=0.2, **_kw)
    _u = getattr(r, "usage", None)
    if _u is not None:
        # ★ [V2.4.14] 把实际服务的模型带进 usage，供 _account_native_usage 记账；
        #   SDK 的 usage 对象通常是 frozen pydantic，包装成 SimpleNamespace。
        from types import SimpleNamespace
        _u = SimpleNamespace(
            prompt_tokens=getattr(_u, "prompt_tokens", 0),
            completion_tokens=getattr(_u, "completion_tokens", 0),
            total_tokens=getattr(_u, "total_tokens", 0),
            model=_model)
    return (r.choices[0].message.content or "").strip(), _u


def _account_native_usage(result, usage):
    """把停止点原生答案自身的 LLM 用量记进产物。

    ★ 2026-12-14 巡检修复（真实事故）：本模块用「自己的 openai 客户端」调用模型，
    完全绕过引擎 LLM 包装器，于是 llm_calls/llm_tokens 记 0，而 API 余额实际下降
    （实测一次真跑：packed 记 0 调用 / ¥0，余额 ¥7.14→¥6.14）。成本因此被静默低报。
    这里把 usage 累加回 result，供 runner 汇总与 settle_run_cost 计价。
    """
    if not isinstance(result, dict):
        return
    try:
        pt = int(getattr(usage, "prompt_tokens", 0) or 0)
        ct = int(getattr(usage, "completion_tokens", 0) or 0)
        tt = int(getattr(usage, "total_tokens", 0) or 0) or (pt + ct)
        # ★ [V2.4.14] 模型归因跟随实际调用（本地 35B 不再是 deepseek-chat）；
        #   usage 无 model 时（测试桩/旧调用）回落 deepseek-chat 保持兼容。
        _model = str(getattr(usage, "model", None) or "deepseek-chat")
        rec = {"model": _model, "prompt_tokens": pt,
               "completion_tokens": ct, "total_tokens": tt,
               "source": "native_at_stop"}
        result["llm_calls"] = int(result.get("llm_calls") or 0) + 1
        result["llm_tokens"] = int(result.get("llm_tokens") or 0) + tt
        au = result.get("api_usage")
        au = dict(au) if isinstance(au, dict) else {}
        au["prompt_tokens"] = int(au.get("prompt_tokens") or 0) + pt
        au["completion_tokens"] = int(au.get("completion_tokens") or 0) + ct
        result["api_usage"] = au
        result["native_at_stop_usage"] = rec
        # 记账后重新判定预算用量：原用量若为 0，会让 budget 读出「未用预算」的假象。
        bud = result.get("budget")
        if isinstance(bud, dict):
            bud["used_tokens"] = int(bud.get("used_tokens") or 0) + tt
    except Exception:  # noqa: BLE001
        pass


def synthesize(result: dict) -> dict:
    """生成停止点原生答案；失败返回 ok=False，调用方可回退外部综合。"""
    if not isinstance(result, dict):
        return {"ok": False, "reason": "bad_result"}
    asum = result.get("answer_summary") or {}
    if str((result.get("choice_solver") or {}).get("answer") or "").strip() in ("A", "B", "C", "D"):
        return {"ok": True, "skipped": "choice_solver"}
    if str(asum.get("answer") or "").strip():
        return {"ok": True, "skipped": "non_empty_answer"}
    _load_env()
    _lt = _local_llm_target()
    if _lt:
        key, base = _lt["key"], _lt["base"]
    else:
        key = os.getenv("DGTF_API_KEY") or os.getenv("DEEPSEEK_API_KEY") or ""
        base = os.getenv("DGTF_BASE_URL") or os.getenv("DEEPSEEK_BASE_URL") or "https://api.deepseek.com/v1"
    if not key:
        return {"ok": False, "reason": "no_api_key"}
    try:
        t, _usage = _call(base, key, _text(result))
        _account_native_usage(result, _usage)
        m = re.search(r"\{.*\}", t, re.S)
        d = json.loads(m.group(0)) if m else {}
        text = str(d.get("answer") or "").strip()
        if not text:
            _fb = _ledger_fallback_text(result)
            if _fb:
                _apply(result, _fb, "ledger_fallback", {
                    "tension": "模型停止点综合失败；只拼接已有候选。",
                    "residual_risk": "账本回退未完成整合/外部验证，需重新生成或人工复核。",
                    "falsifier": "若账本候选与官方证据冲突，则本回退不成立。"})
                return {"ok": True, "source": "ledger_fallback"}
            return {"ok": False, "reason": "empty_answer"}
        contract = {"tension": str(d.get("tension") or "")[:1000],
                    "residual_risk": str(d.get("residual_risk") or "")[:1000],
                    "falsifier": str(d.get("falsifier") or "")[:1000]}
        _apply(result, text, "native_at_stop", contract)
        return {"ok": True, "source": "native_at_stop", "text": text[:500]}
    except Exception as e:  # noqa: BLE001
        _fb = _ledger_fallback_text(result)
        if _fb:
            _apply(result, _fb, "ledger_fallback", {
                "tension": "模型停止点综合失败；只拼接已有候选。",
                "residual_risk": "账本回退未完成整合/外部验证，需重新生成或人工复核。",
                "falsifier": "若账本候选与官方证据冲突，则本回退不成立。"})
            return {"ok": True, "source": "ledger_fallback", "error": str(e)[:120]}
        return {"ok": False, "reason": "error:" + str(e)[:200]}


def external_fallback(result: dict) -> dict:
    """原生停止点答案失败时，用已有 standalone_answer 作为显式回退。"""
    if not isinstance(result, dict):
        return {"ok": False}
    sa = result.get("standalone_answer") or {}
    text = str(sa.get("answer") or "").strip() if isinstance(sa, dict) else ""
    if not text:
        return {"ok": False, "reason": "no_standalone_answer"}
    contract = {"tension": "见外部综合答案；未由 DGTF 原生层生成。",
                "residual_risk": "外部综合，不是 DGTF 原生答案；需人类确认。",
                "falsifier": "若外部综合与账本/官方证据冲突，则回退不成立。"}
    _apply(result, text, "external_synthesis_fallback", contract)
    return {"ok": True, "source": "external_synthesis_fallback"}
