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


def _field(usage, name):
    if isinstance(usage, dict):
        return usage.get(name)
    return getattr(usage, name, None)


def account(result, usage, source):
    """Accumulate one bypass LLM call into result; return the record or None.

    - llm_calls +calls (usage.calls, default 1), llm_tokens +total,
      api_usage.prompt/completion_tokens, budget.used_tokens;
      record stored at result["<source>_usage"].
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
        bud = result.get("budget")
        if isinstance(bud, dict):
            bud["used_tokens"] = _n(bud.get("used_tokens")) + tt
        return rec
    except Exception:  # noqa: BLE001
        return None
