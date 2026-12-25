# -*- coding: utf-8 -*-
"""Bypass LLM call accounting (V2.4.15).

answer_at_stop / choice_solver / standalone_synthesis each call the model with
their own openai client, bypassing the engine LLM wrapper. Without accounting
at each call site, llm_calls / llm_tokens / api_usage / budget silently
under-report (measured: one answer_at_stop call recorded as 0).

Single implementation: pure additive accumulation, never changes existing
field semantics. usage may be a dict or an attribute object (SDK usage /
SimpleNamespace).
"""
from __future__ import annotations


def _n(v):
    try:
        return int(v or 0)
    except (TypeError, ValueError):
        return 0


#: Bypass call stage -> cost bucket (ops = producing the task answer itself,
#: eval = self-measurement/judgement only). Same semantics as engine
#: _LLM_EVAL_STAGES: external validation only judges, so it is eval; the
#: answer-producing bypasses are ops. Unknown sources fall back to ops
#: (never over-count eval).
BYPASS_BUCKETS = {
    "native_at_stop": "ops",
    "choice_solver": "ops",
    "standalone_synthesis": "ops",
    "external_validation": "eval",
}


def bucket(stage):
    return BYPASS_BUCKETS.get(str(stage or ""), "ops")


def _field(usage, name):
    if isinstance(usage, dict):
        return usage.get(name)
    return getattr(usage, name, None)


def account(result, usage, source):
    """Accumulate one bypass LLM call into result; return the record or None.

    - llm_calls +calls (usage.calls, default 1), llm_tokens +total,
      api_usage.prompt/completion_tokens, budget.used_tokens;
      record stored at result["<source>_usage"].
    - stage attribution: llm_by_stage row for source (merged, sorted by
      tokens) and, when result already carries ops/eval split,
      llm_<bucket>_calls/tokens credited by bucket(source)
      (external_validation=eval, answer-producing bypasses=ops).
    - model attribution follows usage.model, falling back to deepseek-chat.
    - missing / all-zero usage records nothing and returns None.
    """
    if not isinstance(result, dict) or usage is None:
        return None
    try:
        pt = _n(_field(usage, "prompt_tokens"))
        ct = _n(_field(usage, "completion_tokens"))
        tt = _n(_field(usage, "total_tokens")) or (pt + ct)
        if not (pt or ct or tt):
            return None
        model = str(_field(usage, "model") or "deepseek-chat")
        # [V2.4.16] aggregated usage may cover several calls ("calls": n).
        calls = _n(_field(usage, "calls")) or 1
        rec = {"model": model, "prompt_tokens": pt,
               "completion_tokens": ct, "total_tokens": tt,
               "calls": calls, "source": str(source)}
        result["llm_calls"] = _n(result.get("llm_calls")) + calls
        result["llm_tokens"] = _n(result.get("llm_tokens")) + tt
        au = result.get("api_usage")
        au = dict(au) if isinstance(au, dict) else {}
        au["prompt_tokens"] = _n(au.get("prompt_tokens")) + pt
        au["completion_tokens"] = _n(au.get("completion_tokens")) + ct
        result["api_usage"] = au
        result["%s_usage" % str(source)] = rec
        # [V2.4.19] llm_served ("which models actually served this run") must
        #   also include bypass call models; aggregate may join models by ",".
        _served = result.get("llm_served")
        if isinstance(_served, dict):
            _ms = [str(x) for x in (_served.get("models") or [])
                   if str(x or "").strip()]
            for _m in [x.strip() for x in model.split(",") if x.strip()]:
                if _m not in _ms:
                    _ms.append(_m)
            _served["models"] = sorted(_ms)
            result["llm_served"] = _served
        # [V2.4.17] keep stage attribution and the ops/eval split consistent
        #   with llm_calls: bypass calls must not be an unattributed remainder.
        _stage = str(source)
        _rows = result.get("llm_by_stage")
        _rows = ([dict(x) for x in _rows if isinstance(x, dict)]
                 if isinstance(_rows, list) else [])
        _hit = None
        for _r in _rows:
            if str(_r.get("stage") or "") == _stage:
                _hit = _r
                break
        if _hit is None:
            _hit = {"stage": _stage, "calls": 0, "tokens": 0, "ms": 0}
            _rows.append(_hit)
        _hit["calls"] = _n(_hit.get("calls")) + calls
        _hit["tokens"] = _n(_hit.get("tokens")) + tt
        _rows.sort(key=lambda r: (-_n(r.get("tokens")),
                                  str(r.get("stage") or "")))
        result["llm_by_stage"] = _rows
        if "llm_ops_calls" in result or "llm_eval_calls" in result:
            for _k in ("llm_ops_calls", "llm_ops_tokens",
                       "llm_eval_calls", "llm_eval_tokens"):
                result[_k] = _n(result.get(_k))
            _bk = bucket(_stage)
            result["llm_" + _bk + "_calls"] += calls
            result["llm_" + _bk + "_tokens"] += tt
        bud = result.get("budget")
        if isinstance(bud, dict):
            bud["used_tokens"] = _n(bud.get("used_tokens")) + tt
        return rec
    except Exception:  # noqa: BLE001
        return None
