# -*- coding: utf-8 -*-
"""Execution-plane adapters for the native DGTF runtime.

A LayerExecutor receives the layer entry and a read-only context, and returns
a contract-valid LayerResult. ReferenceExecutor is deterministic and is used
for architecture tests; it never pretends to be an LLM.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from dgtf_super_agent.src.dgtf_v2_port.contracts import (
    LAYER_CONTRACTS, LayerResult, LayerState, validate_result)


class LayerExecutor(Protocol):
    def execute(self, entry: str, context: dict) -> LayerResult: ...





class LayerExecutionError(RuntimeError):
    def __init__(self, message: str, *, flags=None, tokens: int = 0):
        super().__init__(message)
        self.flags = list(flags or [])
        self.tokens = int(tokens or 0)


def _extract_json(text: str):
    import json as _json
    raw = str(text or "").strip()
    if raw.startswith("```"):
        raw = raw.strip("`")
        if raw.startswith("json"):
            raw = raw[4:]
    i, j = raw.find("{"), raw.rfind("}")
    if i < 0 or j <= i:
        raise ValueError("no JSON object")
    return _json.loads(raw[i:j + 1])


def _llm_from_ctx(ctx: dict):
    c = dict(ctx or {})
    for key in ("native_llm", "llm"):
        llm = c.get(key)
        if llm is not None and hasattr(llm, "complete"):
            return llm
    import os as _os
    key_env = "DEEPSEEK_API_KEY"
    if not _os.getenv(key_env):
        for k in ("Super_Agent_API_KEY", "Super-Agent_API_KEY", "DGTF_API_KEY"):
            if _os.getenv(k):
                key_env = k
                break
    _base = str(_os.getenv("DGTF_NATIVE_BASE_URL")
                or _os.getenv("DGTF_BASE_URL") or "")
    _model = str(_os.getenv("DGTF_NATIVE_MODEL") or "")
    if not _model or not _base:
        try:
            from dgtf_app import llm_credentials as _lc
            _base = _base or str(_lc.base_url() or "")
            _model = _model or str(_lc.model() or "deepseek-chat")
        except Exception:
            pass
    if not _os.getenv(key_env):
        try:
            from dgtf_app import llm_credentials as _lc
            if not str(_lc.api_key() or "").strip():
                return None
        except Exception:
            return None
    # ★ 余额兜底：native 层过去绕过 backend 注册表直接建付费客户端，
    #   DeepSeek 欠费时整条 SA 链 402 全挂。这里复用 remote_balance 判定：
    #   只有"明确欠费"才切到 WorkBuddy CLI（用户自己的额度）；探测失败/未知
    #   仍走原付费客户端（真撞 402 由上层处理），避免误杀。
    if not c.get("skip_balance_probe"):
        try:
            from dgtf_app import llm_credentials as _lc
            _key = _os.getenv(key_env) or str(_lc.api_key() or "")
            from dgtf_engine.sa.remote_balance import check_balance as _cb
            if _cb(_key, _base).get("usable") is False:
                from dgtf_engine.sa.llm import WorkBuddyLLM
                return WorkBuddyLLM(model=_os.getenv(
                    "DGTF_WORKBUDDY_MODEL", "hy4flash"))
        except Exception:
            pass
    from dgtf_engine.sa.llm import OpenAICompatibleClient
    return OpenAICompatibleClient(
        base_url=_base or "https://api.deepseek.com/v1",
        model=_model or "deepseek-chat",
        api_key_env=key_env, timeout=120.0)


LAYER_PROMPTS = {
    "0": (
        "你是 DGTF 0 层（修行·发散）执行器。只摊开问题的潜在方面，"
        "不回答、不裁决、不闭合。只输出 JSON，字段："
        "aspect_map（数组，每项 {id,aspect,polarity,novelty,evidence}，非空）、"
        "suspensions（数组，每项 {target,reason,status}）、"
        "probe_queue（数组，每项 {question}）、novelty_curve（数字数组）。"
        "禁止输出 answer/decision/closure/final_claim。"),
    "1": (
        "你是 DGTF 1 层（研究·收敛）执行器。对可判定子问题给三态答案。"
        "只输出 JSON，字段：answer_set（数组，每项 {id,question,label,"
        "answer,citations,confidence}；label∈decidable/partial/undecidable；"
        "decidable 必须带 citations）、abstentions（数组）、coverage（0..1）、"
        "citations（数组）、debt_set（数组）。禁止 closure/action_plan/final_decision。"),
    "both": (
        "你是 DGTF both 层（对撞·辩证）执行器。把 0 的方面与 1 的答案放进论证场，"
        "输出综合与未决。只输出 JSON，字段：synthesis（非空字符串）、"
        "argument_graph（对象，至少含 defeated 和 undecided 两个数组）、"
        "tension_set（数组）、defeated_claims（数组）。"
        "禁止 final_decision/action_plan；不得删除败方。"),
    "all": (
        "你是 DGTF all 层（元·闭合）执行器。只做决策级闭合，不重写前层内容。"
        "只输出 JSON，字段：decision（字符串）、actions（非空数组，每项 "
        "{owner,deadline,acceptance,rollback}）、not_do（非空数组）、"
        "residual_risks（非空数组）、provenance（数组）、confidence（0..1）。"
        "禁止 new_content/rewrite_layers/delete_flags。"),
}


def _normalize_artifacts(entry: str, raw: dict) -> dict:
    if not isinstance(raw, dict):
        raise ValueError("LLM 未返回 JSON 对象")
    art = dict(raw)
    if entry == "0":
        amp = art.get("aspect_map")
        if not isinstance(amp, list) or not amp:
            raise ValueError("0 层 aspect_map 为空")
        for key in ("suspensions", "probe_queue", "novelty_curve"):
            if not isinstance(art.get(key), list):
                art[key] = []
        for bad in ("answer", "decision", "closure", "final_claim"):
            art.pop(bad, None)
    elif entry == "1":
        ans = art.get("answer_set")
        if not isinstance(ans, list):
            raise ValueError("1 层 answer_set 必须是数组")
        for a in ans:
            if not isinstance(a, dict):
                raise ValueError("1 层 answer_set 元素必须是对象")
            if a.get("label") not in ("decidable", "partial", "undecidable"):
                raise ValueError("1 层三态标签非法")
            if a.get("label") == "decidable" and not a.get("citations"):
                raise ValueError("1 层 decidable 必须带 citations")
        art["abstentions"] = list(art.get("abstentions") or [])
        art["citations"] = list(art.get("citations") or [])
        art["debt_set"] = list(art.get("debt_set") or [])
        try:
            art["coverage"] = max(0.0, min(1.0, float(art.get("coverage") or 0.0)))
        except Exception:
            art["coverage"] = 0.0
    elif entry == "both":
        graph = art.get("argument_graph")
        if not isinstance(graph, dict):
            raise ValueError("both 层 argument_graph 必须是对象")
        for key in ("defeated", "undecided"):
            if not isinstance(graph.get(key), list):
                graph[key] = []
        art["argument_graph"] = graph
        if not str(art.get("synthesis") or "").strip():
            raise ValueError("both 层 synthesis 为空")
        art["tension_set"] = list(art.get("tension_set") or [])
        art["defeated_claims"] = list(art.get("defeated_claims") or [])
    elif entry == "all":
        acts = art.get("actions")
        if not isinstance(acts, list) or not acts:
            raise ValueError("all 层 actions 为空")
        for a in acts:
            if not isinstance(a, dict):
                raise ValueError("all 层 action 必须是对象")
            for f in ("owner", "deadline", "acceptance", "rollback"):
                if not a.get(f):
                    raise ValueError("all 层 action 缺 " + f)
        for key in ("not_do", "residual_risks", "provenance"):
            if not isinstance(art.get(key), list) or not art.get(key):
                raise ValueError("all 层缺 " + key)
        if not str(art.get("decision") or "").strip():
            raise ValueError("all 层 decision 为空")
        try:
            art["confidence"] = max(0.0, min(1.0, float(art.get("confidence") or 0.0)))
        except Exception:
            art["confidence"] = 0.0
    return art


class LLMLayerExecutor:
    """Real LLM execution plane; validates contract and retries once."""
    def __init__(self, llm=None, retries: int = 1, max_output_tokens: int = 0):
        self.llm = llm
        self.retries = max(0, int(retries))
        if not max_output_tokens:
            try:
                max_output_tokens = int(__import__("os").getenv(
                    "DGTF_NATIVE_MAX_OUTPUT_TOKENS", "2000") or 2000)
            except Exception:
                max_output_tokens = 2000
        self.max_output_tokens = max(0, int(max_output_tokens))
        self.cost_cny = 0.0

    def _record_cost(self, llm) -> None:
        try:
            usage = dict(getattr(llm, "last_usage", {}) or {})
            from dgtf_engine.sa.cost_dashboard import _row_cost
            row = {
                "cache_hit_tokens": int(usage.get("prompt_cache_hit_tokens") or 0),
                "cache_miss_tokens": int(usage.get("prompt_cache_miss_tokens") or 0),
                "completion_tokens": int(usage.get("completion_tokens") or 0),
                "model": str(getattr(llm, "model", "") or ""),
                "ts": __import__("time").time(),
            }
            self.cost_cny += float(_row_cost(row) or 0.0)
        except Exception:
            pass

    def _client(self, context):
        return self.llm or _llm_from_ctx(context)

    def execute(self, entry: str, context: dict) -> LayerResult:
        llm = self._client(context)
        if llm is None:
            raise LayerExecutionError("no_llm_credential", flags=["no_llm"])
        contract = LAYER_CONTRACTS[entry]
        prior = {k: v for k, v in dict(context.get("views") or {}).items()
                 if k in ("0", "1", "both", "all")}
        user = ("问题：\n" + str(context.get("question") or "")[:8000]
                + "\n\n前序层产物：\n"
                + __import__("json").dumps(prior, ensure_ascii=False)[:12000]
                + "\n\nEML 检索先验（只作参考，不是答案）：\n"
                + __import__("json").dumps(
                    list(context.get("memory_recall") or [])[:8],
                    ensure_ascii=False)[:6000]
                + "\n\n外部证据（只作参考，须引用 URL/日期；无证据不得编造）：\n"
                + __import__("json").dumps(list(context.get("evidence") or [])[:8], ensure_ascii=False)[:8000]
                + (chr(10) * 2) + "当前本地时间（真实系统时钟，涉及今天/日期/现在必须使用）："
                + __import__("dgtf_engine.sa.clock", fromlist=["now_line"]).now_line()
                + "\n\n本层契约：\n目标：" + contract.objective
                + "\n必须输出：" + ", ".join(contract.outputs)
                + "\n禁止输出：" + ", ".join(contract.forbidden)
                + "\n只输出 JSON。")
        last_err = ""
        total_tokens = 0
        for attempt in range(self.retries + 1):
            before = int(getattr(llm, "total_tokens", 0) or 0)
            prompt = user if not last_err else (user + "\n\n上次输出被契约拒绝："
                                                + last_err + "\n请修正并只输出 JSON。")
            try:
                try:
                    if self.max_output_tokens and hasattr(llm, "max_tokens"):
                        llm.max_tokens = int(self.max_output_tokens)
                except Exception:
                    pass
                text = llm.complete(LAYER_PROMPTS[entry], prompt, json_mode=True)
                self._record_cost(llm)
                total_tokens += max(0, int(getattr(llm, "total_tokens", 0) or 0) - before)
                art = _normalize_artifacts(entry, _extract_json(text))
                state = _state_from_artifacts(entry, art,
                                              int((context.get("rounds") or {}).get(entry, 0)) + 1)
                result = LayerResult(entry, art, state, calls=1, tokens=total_tokens,
                                     flags=(["llm_retry"] if attempt else []),
                                     provenance=["llm:" + entry + ":r" + str(state.rounds)])
                validate_result(contract, result)
                return result
            except Exception as exc:  # noqa: BLE001
                total_tokens += max(0, int(getattr(llm, "total_tokens", 0) or 0) - before)
                last_err = "%s: %s" % (type(exc).__name__, str(exc)[:400])
        raise LayerExecutionError("contract_rejected: " + last_err,
                                  flags=["contract_retry_exhausted"],
                                  tokens=total_tokens)


def _state_from_artifacts(entry: str, art: dict, rounds: int) -> LayerState:
    if entry == "0":
        curve = art.get("novelty_curve") or []
        novelty = float(curve[-1]) if curve else 0.0
        return LayerState("0", rounds=rounds, novelty=novelty, status="done",
                          cost_tokens=0)
    if entry == "1":
        return LayerState("1", rounds=rounds,
                          coverage=float(art.get("coverage") or 0.0),
                          debt=len(art.get("debt_set") or []), status="done")
    if entry == "both":
        return LayerState("both", rounds=rounds,
                          conflicts_open=len(art.get("tension_set") or []),
                          status="done")
    return LayerState("all", rounds=rounds,
                      confidence=float(art.get("confidence") or 0.0),
                      status="done")


def _view_from_result(entry: str, result: LayerResult) -> dict:
    a = dict(result.artifacts or {})
    if entry == "0":
        return {"candidates": list(a.get("aspect_map") or []),
                "amps": list(a.get("suspensions") or []),
                "suspensions": list(a.get("suspensions") or [])}
    if entry == "1":
        return {"candidates": list(a.get("answer_set") or []),
                "provenance": list(a.get("citations") or []),
                "abstentions": list(a.get("abstentions") or [])}
    if entry == "both":
        graph = dict(a.get("argument_graph") or {})
        return {"threads": list(a.get("tension_set") or []),
                "adjudications": list(graph.get("defeated") or []),
                "candidates": list(graph.get("claims") or [])}
    if entry == "all":
        return {"actions": list(a.get("actions") or []),
                "residual_risks": list(a.get("residual_risks") or []),
                "not_do": list(a.get("not_do") or []),
                "decision": str(a.get("decision") or ""),
                "provenance": list(a.get("provenance") or [])}
    return {}


@dataclass
class ReferenceExecutor:
    """Deterministic reference execution; mirrors the V2 reference orchestrator."""
    suspensions_n: int = 0
    tension_n: int = 0
    with_actions: bool = True

    def execute(self, entry: str, context: dict) -> LayerResult:
        q = str(context.get("question") or "")
        rounds = int((context.get("rounds") or {}).get(entry, 0)) + 1
        if entry == "0":
            aspects = [{"id": "A%d" % i, "aspect": "方面-%d" % i,
                        "polarity": "阴" if i % 2 else "阳",
                        "novelty": round(max(0.05, 0.7 - 0.1 * i), 3),
                        "evidence": "ref-%d" % i}
                       for i in range(1, 4)]
            suspensions = [{"target": "A%d" % (i + 1), "reason": "待定",
                            "status": "active"} for i in range(self.suspensions_n)]
            art = {"aspect_map": aspects, "suspensions": suspensions,
                   "probe_queue": [{"question": "方面%d 的反面？" % i}
                                   for i in range(1, 3)],
                   "novelty_curve": [0.2, 0.4, 0.55][:rounds]}
            st = LayerState("0", rounds=rounds, novelty=min(1.0, 0.2 + 0.2 * rounds),
                            status="done", cost_tokens=100)
            return LayerResult("0", art, st, calls=1, tokens=100,
                               provenance=["ref:0:%d" % rounds])
        if entry == "1":
            answers = [{"id": "Q1", "question": "可判定子问题",
                        "label": "decidable", "answer": "参考答案（条件化）",
                        "citations": ["A1"], "confidence": 0.7}]
            art = {"answer_set": answers, "abstentions": [],
                   "coverage": 1.0, "citations": ["A1"], "debt_set": []}
            st = LayerState("1", rounds=rounds, coverage=1.0,
                            status="done", cost_tokens=150)
            return LayerResult("1", art, st, calls=1, tokens=150,
                               provenance=["ref:1:%d" % rounds, "A1"])
        if entry == "both":
            tensions = [{"id": "T%d" % i, "claim_a": "C1", "claim_b": "C2",
                         "severity": 0.5, "status": "open"}
                        for i in range(1, self.tension_n + 1)]
            graph = {"claims": [{"id": "C1", "text": "参考主张", "support": ["A1"]}],
                     "attacks": [], "defeated": [],
                     "undecided": [x["id"] for x in tensions]}
            art = {"synthesis": "在条件 X 下参考主张成立；保留未决张力。",
                   "argument_graph": graph,
                   "tension_set": tensions,
                   "defeated_claims": []}
            st = LayerState("both", rounds=rounds,
                            conflicts_open=len(tensions), status="done",
                            cost_tokens=120)
            return LayerResult("both", art, st, calls=1, tokens=120,
                               provenance=["ref:both:%d" % rounds])
        if entry == "all":
            actions = ([{"owner": "研究", "deadline": "T+1",
                         "acceptance": "覆盖 Q1", "rollback": "回到上一版"}]
                       if self.with_actions else [])
            art = {"decision": "参考闭合：在条件 X 下执行方案 A。",
                   "actions": actions,
                   "not_do": ["不在证据不足时宣称确定"],
                   "residual_risks": ["未决张力仍需观察"],
                   "provenance": ["ref:0", "ref:1", "ref:both"],
                   "confidence": 0.6}
            st = LayerState("all", rounds=rounds, status="done",
                            confidence=0.6, cost_tokens=100)
            return LayerResult("all", art, st, calls=1, tokens=100,
                               provenance=list(art["provenance"]))
        raise ValueError("unknown layer: " + str(entry))
