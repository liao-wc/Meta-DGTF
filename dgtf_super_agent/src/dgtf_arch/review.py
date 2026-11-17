# -*- coding: utf-8 -*-
"""Review/repair loop extracted from the old v2_mainchain.

Reusable rules:
- explicit negative verdicts block; positive reviews often contain 未发现/未明确
- bounded repair attempts with before/after chars and delta
- empty/identical repair never counts as a repair
"""
from __future__ import annotations

NEGATIVE_MARKERS = (
    "复核未通过", "不通过", "未通过", "任务未完成", "未完成关键",
    "存在关键遗漏", "关键步骤缺失", "答案不完整", "答案截断",
    "建议阻断", "不建议通过", "复核失败",
)
POSITIVE_MARKERS = (
    "复核通过", "任务已完成", "任务完成", "整体任务完成",
    "未发现关键步骤遗漏", "未发现遗漏", "不需要修复", "无需修复",
    "可以交付", "通过复核",
)


def review_is_negative(text: str) -> bool:
    raw = str(text or "")
    if any(p in raw for p in POSITIVE_MARKERS):
        return False
    return any(n in raw for n in NEGATIVE_MARKERS)


def review_and_repair(answer: str, review_fn=None, repair_fn=None,
                      max_repairs: int = 2, emit=None) -> dict:
    """Bounded review/repair; returns the final answer and a full record."""
    current = str(answer or "")
    reviews = []
    repairs = []
    deltas = []
    negative = False
    if review_fn is None:
        return {"answer": current, "reviews": [], "repairs": [],
                "review_repairs": 0, "repair_deltas": [], "negative": False}
    for attempt in range(max(0, int(max_repairs)) + 1):
        try:
            review = str(review_fn(current) or "").strip()
        except Exception as exc:  # noqa: BLE001
            review = ""
            row = {"attempt": attempt, "review": "",
                   "negative": False,
                   "error": "%s: %s" % (type(exc).__name__, str(exc)[:160])}
            reviews.append(row)
            if emit:
                try:
                    emit({"type": "review_error", **row})
                except Exception:
                    pass
            break
        negative = review_is_negative(review)
        row = {"attempt": attempt, "review": review[:4000],
               "negative": bool(negative)}
        reviews.append(row)
        if emit:
            try:
                emit({"type": "review", **row})
            except Exception:
                pass
        if not review or not negative or attempt >= int(max_repairs) or repair_fn is None:
            break
        before = len(current)
        try:
            revised = str(repair_fn(current, review) or "").strip()
        except Exception as exc:  # noqa: BLE001
            if emit:
                try:
                    emit({"type": "repair_error",
                          "error": "%s: %s" % (type(exc).__name__,
                                               str(exc)[:160])})
                except Exception:
                    pass
            break
        if not revised or revised == current:
            break
        current = revised
        delta = len(current) - before
        deltas.append(delta)
        repair = {"attempt": attempt + 1, "before_chars": before,
                  "chars": len(current), "delta": delta}
        repairs.append(repair)
        if emit:
            try:
                emit({"type": "repair", **repair})
            except Exception:
                pass
    return {"answer": current, "reviews": reviews, "repairs": repairs,
            "review_repairs": len(repairs), "repair_deltas": deltas,
            "negative": bool(negative)}


def _review_client():
    """Remote LLM for full-power review/repair; None when no credential."""
    import os as _os
    try:
        from ..llm import OpenAICompatibleClient
        key_env = str(_os.getenv("DGTF_REVIEW_KEY_ENV")
                      or "DEEPSEEK_API_KEY").strip() or "DEEPSEEK_API_KEY"
        if not _os.getenv(key_env):
            for _k in ("DEEPSEEK_API_KEY", "Super_Agent_API_KEY",
                       "Super-Agent_API_KEY", "DGTF_API_KEY"):
                if _os.getenv(_k):
                    key_env = _k
                    break
        if not _os.getenv(key_env):
            return None
        base = str(_os.getenv("DGTF_REVIEW_BASE_URL")
                   or _os.getenv("DGTF_BASE_URL")
                   or "https://api.deepseek.com/v1")
        model = str(_os.getenv("DGTF_REVIEW_MODEL") or "deepseek-chat")
        return OpenAICompatibleClient(base_url=base, model=model,
                                      api_key_env=key_env, timeout=90.0)
    except Exception:
        return None


def _fallback_review(answer: str) -> str:
    t = str(answer or "")
    if not t.strip():
        return "复核未通过：答案为空"
    if any(m in t for m in ("我先", "我将", "正在读取", "接下来我")):
        return "复核未通过：答案仍是过程性文本"
    if t.strip().startswith(("{", "[")):
        return "复核未通过：答案疑似内部 JSON"
    return "复核通过：未发现明显问题"


def _parse_verdict(text: str) -> str:
    raw = str(text or "").strip()
    try:
        import json as _json
        i, j = raw.find("{"), raw.rfind("}")
        if i >= 0 and j > i:
            obj = _json.loads(raw[i:j + 1])
            if bool(obj.get("negative")):
                return "复核未通过：" + str(obj.get("reason")
                                           or obj.get("suggestions") or "")[:500]
            return "复核通过"
    except Exception:
        pass
    return raw[:1000] if raw else "复核通过"


def make_llm_reviewer(task: str):
    client = _review_client()
    if client is None:
        return _fallback_review

    def reviewer(answer: str) -> str:
        system = ("你是 Super Agent 的复核器。只判断答案是否完整、可交付，"
                  "不重写答案。输出 JSON：{negative: bool, reason: string}。")
        user = ("任务：\n" + str(task or "")[:4000]
                + "\n\n候选答案：\n" + str(answer or "")[:12000]
                + "\n\n若答案为空、仍是过程性文本、占位、或明显未完成任务，negative=true；"
                  "否则 false。只输出 JSON。")
        try:
            txt = client.complete(system, user, json_mode=True)
            return _parse_verdict(txt)
        except Exception:
            return _fallback_review(answer)
    return reviewer


def make_llm_repairer(task: str):
    client = _review_client()
    if client is None:
        return None

    def repairer(answer: str, review: str) -> str:
        system = ("你是 Super Agent 的修复器。根据复核意见修正答案；"
                  "保持事实与用户要求，不要解释过程，直接输出修复后的完整答案。")
        user = ("任务：\n" + str(task or "")[:4000]
                + "\n\n复核意见：\n" + str(review or "")[:4000]
                + "\n\n候选答案：\n" + str(answer or "")[:12000])
        try:
            txt = str(client.complete(system, user) or "").strip()
            return txt if txt and txt != str(answer or "").strip() else ""
        except Exception:
            return ""
    return repairer


def full_power_review_and_repair(task: str, answer: str, max_repairs: int = 1) -> dict:
    """LLM review + bounded repair for non-chat tasks; deterministic fallback."""
    out = review_and_repair(
        answer, make_llm_reviewer(task), make_llm_repairer(task),
        max_repairs=max(0, int(max_repairs or 0)))
    out["full_power"] = True
    out["llm_reviewer"] = _review_client() is not None
    return out


def native_contract_review(answer: str, quality: dict = None,
                           closure: dict = None) -> dict:
    """Native-aware review: contract/quality pass is the review signal.

    Used for dgtf_native when its four-layer contracts, closure and quality
    rubric are complete. Avoids LLM review killing an honest "insufficient
    evidence" answer while still rejecting empty/process/placeholder output.
    """
    a = str(answer or "")
    q = dict(quality or {})
    c = dict(closure or {})
    checks = dict(q.get("checks") or {})
    need = ("decision", "actions", "not_do", "residual_risks", "provenance")
    reasons = []
    if not a.strip():
        reasons.append("答案为空")
    if float(q.get("score") or 0) < 70:
        reasons.append("quality<%s" % q.get("score"))
    if not all(c.get(k) for k in need):
        reasons.append("closure 不完整")
    if checks and not bool(checks.get("not_process", True)):
        reasons.append("过程性文本")
    negative = bool(reasons)
    review = ("native 契约复核未通过：" + "；".join(reasons)
              if negative else "native 契约复核通过：四层契约/closure/quality 完整")
    return {"answer": a, "reviews": [{"attempt": 0, "review": review,
                                      "negative": negative}],
            "repairs": [], "review_repairs": 0, "repair_deltas": [],
            "negative": negative, "full_power": True, "native_aware": True,
            "quality": q}
