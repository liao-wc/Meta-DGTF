# -*- coding: utf-8 -*-
"""无模型上下文裁剪（DSH compaction-tool-result-pruner 的 SA 适配层）。

设计约束：
- 只改发给模型的 messages 副本，不改运行记录/证据原文；
- 最近 N 条工具结果保持完整，旧结果做 head/middle/tail 剪枝；
- 相同内容的重复工具结果折叠为引用，减少重复 token；
- 纯函数、可回放、可单测；不调用 LLM。
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from typing import Iterable

DEFAULT_KEEP_RECENT_TOOL_RESULTS = 2
DEFAULT_MAX_TOOL_RESULT_CHARS = 2400
DEFAULT_MAX_TOTAL_TOOL_CHARS = 16000
DEFAULT_CONTEXT_TOKEN_LIMIT = 32000

POLICY_PATH = (Path(__file__).resolve().parents[2] / "dgtf_memory"
               / "agent_console" / "sa_context_policy.json")
DEFAULT_POLICY = {
    "keep_recent_tool_results": DEFAULT_KEEP_RECENT_TOOL_RESULTS,
    "max_tool_result_chars": DEFAULT_MAX_TOOL_RESULT_CHARS,
    "max_total_tool_chars": DEFAULT_MAX_TOTAL_TOOL_CHARS,
    "source": "default",
}


def context_pressure(prompt_tokens, token_limit=DEFAULT_CONTEXT_TOKEN_LIMIT) -> float:
    try:
        p = int(prompt_tokens or 0)
        lim = max(1, int(token_limit or DEFAULT_CONTEXT_TOKEN_LIMIT))
        return max(0.0, min(1.5, float(p) / float(lim)))
    except (TypeError, ValueError):
        return 0.0


def adaptive_tool_char_budget(base_chars, prompt_tokens,
                              token_limit=DEFAULT_CONTEXT_TOKEN_LIMIT,
                              min_ratio=0.35) -> int:
    """按上次实际 prompt_tokens 压力收缩工具结果字符预算。

    压力 < 55% 不收缩；55/70/85% 三档分别保留 80/60/40%。
    这是 DSH token-meter 思想的无模型近似，避免小上下文后端被塞爆。
    """
    try:
        base = max(500, int(base_chars or DEFAULT_MAX_TOTAL_TOOL_CHARS))
    except (TypeError, ValueError):
        base = DEFAULT_MAX_TOTAL_TOOL_CHARS
    ratio = context_pressure(prompt_tokens, token_limit)
    if ratio < 0.55:
        shrink = 1.0
    elif ratio < 0.70:
        shrink = 0.80
    elif ratio < 0.85:
        shrink = 0.60
    else:
        shrink = max(0.2, float(min_ratio or 0.35))
    return max(500, int(base * shrink))


def load_policy(path=None) -> dict:
    """读取可动态调整的 SA 上下文策略；DSH 复用参数可写入同一文件。"""
    p = Path(path or os.getenv("DGTF_SA_CONTEXT_POLICY") or POLICY_PATH)
    out = dict(DEFAULT_POLICY)
    try:
        if p.is_file():
            data = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                for k in ("keep_recent_tool_results", "max_tool_result_chars",
                          "max_total_tool_chars", "source", "dsh_baseline"):
                    if k in data:
                        out[k] = data[k]
                if isinstance(data.get("tool_result_pruner"), dict):
                    tr = data["tool_result_pruner"]
                    for src, dst in (("keep_recent", "keep_recent_tool_results"),
                                     ("max_chars", "max_tool_result_chars"),
                                     ("max_total_chars", "max_total_tool_chars")):
                        if src in tr:
                            out[dst] = tr[src]
    except Exception:
        pass
    try:
        out["keep_recent_tool_results"] = max(
            0, int(out.get("keep_recent_tool_results") or 0))
        out["max_tool_result_chars"] = max(
            200, int(out.get("max_tool_result_chars") or DEFAULT_MAX_TOOL_RESULT_CHARS))
        out["max_total_tool_chars"] = max(
            1000, int(out.get("max_total_tool_chars") or DEFAULT_MAX_TOTAL_TOOL_CHARS))
    except Exception:
        out.update(DEFAULT_POLICY)
    out["path"] = str(p)
    return out


def estimate_tokens(text) -> int:
    """确定性 token 估算：CJK 约 1 token/字，ASCII 约 1 token/4 字符。"""
    s = str(text or "")
    if not s:
        return 0
    cjk = sum(1 for ch in s if "\u4e00" <= ch <= "\u9fff")
    other = len(s) - cjk
    return int(cjk + max(1, other) / 4)


def _sha(text) -> str:
    return hashlib.sha256(str(text).encode("utf-8", "replace")).hexdigest()[:12]


def prune_text(text, max_chars=DEFAULT_MAX_TOOL_RESULT_CHARS,
               head_ratio=0.35, middle_ratio=0.25, tail_ratio=0.40) -> str:
    """保留首/中/尾，中间用稳定标记替换；短文本原样返回。"""
    s = str(text or "")
    cap = max(200, int(max_chars or DEFAULT_MAX_TOOL_RESULT_CHARS))
    if len(s) <= cap:
        return s
    h = max(40, int(cap * head_ratio))
    m = max(20, int(cap * middle_ratio))
    t = max(40, int(cap * tail_ratio))
    mid_start = max(h, (len(s) - m) // 2)
    mid_end = min(len(s) - t, mid_start + m)
    return (
        s[:h]
        + "\n…[SA context pruned " + str(len(s) - h - (mid_end - mid_start) - t)
        + " chars; sha=" + _sha(s) + "]…\n"
        + s[mid_start:mid_end]
        + "\n…[SA context pruned middle/tail boundary]…\n"
        + s[-t:]
    )


def _tool_content(msg) -> str:
    try:
        return str((msg or {}).get("content") or "")
    except Exception:
        return ""


def _is_tool_msg(msg) -> bool:
    return isinstance(msg, dict) and str(msg.get("role") or "") == "tool"


def _msg_tool_id(msg) -> str:
    if not isinstance(msg, dict):
        return ""
    return str(msg.get("tool_call_id") or msg.get("id") or "")


def prune_messages(messages: Iterable[dict],
                   keep_recent_tool_results=None,
                   max_tool_result_chars=None,
                   max_total_tool_chars=None) -> tuple[list[dict], dict]:
    """返回 (新 messages, stats)。原 messages 不被修改。"""
    policy = load_policy()
    if keep_recent_tool_results is None:
        keep_recent_tool_results = policy["keep_recent_tool_results"]
    if max_tool_result_chars is None:
        max_tool_result_chars = policy["max_tool_result_chars"]
    if max_total_tool_chars is None:
        max_total_tool_chars = policy["max_total_tool_chars"]
    src = [dict(x) if isinstance(x, dict) else x for x in (messages or [])]
    tool_idx = [i for i, m in enumerate(src) if _is_tool_msg(m)]
    if not tool_idx:
        return src, {"pruned": 0, "deduped": 0,
                     "before_chars": 0, "after_chars": 0,
                     "estimated_tokens_before": 0,
                     "estimated_tokens_after": 0}
    keep = max(0, int(keep_recent_tool_results if keep_recent_tool_results is not None else 2))
    protected = set(tool_idx[-keep:]) if keep else set()
    seen = {}
    before = after = 0
    pruned = deduped = 0
    total_tool_chars = 0
    for i in tool_idx:
        msg = src[i]
        content = _tool_content(msg)
        before += len(content)
        if i in protected:
            total_tool_chars += len(content)
            after += len(content)
            seen.setdefault(_sha(content), i)
            continue
        h = seen.get(_sha(content))
        if h is not None:
            replacement = ("[SA context: duplicate tool result of "
                           "tool_call_id=" + _msg_tool_id(src[h])[:80]
                           + "; sha=" + _sha(content) + "]")
            deduped += 1
        else:
            cap = max(200, int(max_tool_result_chars or DEFAULT_MAX_TOOL_RESULT_CHARS))
            # 总工具字符预算：越靠后保留越多，越靠前压得越短。
            remaining_budget = max(0, int(max_total_tool_chars or DEFAULT_MAX_TOTAL_TOOL_CHARS)
                                   - total_tool_chars)
            allowed = min(cap, max(240, remaining_budget // 3))
            replacement = prune_text(content, allowed)
            if replacement != content:
                pruned += 1
        msg["content"] = replacement
        total_tool_chars += len(replacement)
        after += len(replacement)
        seen.setdefault(_sha(content), i)
    # 工具结果总量仍超预算：从最旧开始再压一遍（保持最近保护）。
    over = max(0, after - int(max_total_tool_chars or DEFAULT_MAX_TOTAL_TOOL_CHARS))
    if over:
        for i in tool_idx:
            if over <= 0:
                break
            if i in protected:
                continue
            c = _tool_content(src[i])
            target = max(160, len(c) - over)
            new = prune_text(c, target)
            if new != c:
                over -= max(0, len(c) - len(new))
                after -= max(0, len(c) - len(new))
                pruned += 1
                src[i]["content"] = new
    return src, {
        "pruned": pruned,
        "deduped": deduped,
        "before_chars": before,
        "after_chars": after,
        "estimated_tokens_before": estimate_tokens("x" * before),
        "estimated_tokens_after": estimate_tokens("x" * after),
        "protected": len(protected),
    }


def compacted_tool_stats(messages) -> dict:
    tool_msgs = [m for m in (messages or []) if _is_tool_msg(m)]
    total = sum(len(_tool_content(m)) for m in tool_msgs)
    return {"tool_messages": len(tool_msgs), "tool_chars": total,
            "estimated_tokens": estimate_tokens("x" * total)}
