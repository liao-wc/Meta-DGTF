# -*- coding: utf-8 -*-
"""Deterministic task profile: intent, side effects, complexity, evidence."""
from __future__ import annotations



PROFILE_SCHEMA = "meta_dgtf.super_agent.task_profile.v1"

_DEEP = ("完整研究", "深度研究", "深度分析", "全面调研", "整跑引擎",
         "生产链", "四层推理", "full research", "deep research")
_EVIDENCE = ("证据", "来源", "引用", "最新", "数据", "调研", "证明", "核实")
_UNCERTAIN = ("风险", "优劣", "不确定", "可能", "边界", "取舍", "冲突")
_DECISION = ("决策", "建议", "该不该", "是否", "选哪个", "结论")
_CREATE = ("写一份", "生成文件", "报告", "文档", "代码", "实现", "创建")
_MULTI = ("分别", "两个", "三个", "多份", "同时", "以及", "并且", "然后")
_TOOL_HINTS = ("读取", "查看", "列出", "文件", "目录", "代码", "仓库", "readme",
               "脚本", "日志", "搜索", "扫描", "grep", "打开", "定位", "工作区")


def _contains(text: str, words) -> bool:
    return any(w in text for w in words)


def build_profile(task: str, ctx: dict = None, request: dict = None) -> dict:
    c = dict(ctx or {})
    req = dict(request or {})
    from dgtf_engine.sa import backend_dispatch as bd
    text = str(task or req.get("task") or "")
    low = text.lower()
    write = bd.write_intent(text, c)
    tools = bool(write or (bd.needs_tools(text, c)
                           and any(w in low for w in _TOOL_HINTS)))
    images = bool(c.get("images") or req.get("images"))
    deep = _contains(low, _DEEP)
    evidence = deep or _contains(low, _EVIDENCE) or tools
    uncertain = _contains(low, _UNCERTAIN)
    decision = _contains(low, _DECISION) or deep
    create = _contains(low, _CREATE)
    multi = sum(1 for w in _MULTI if w in low) >= 2

    side_effect = "none"
    if write:
        side_effect = "execute" if any(w in low for w in (
            "运行", "执行", "测试", "构建", "编译", "部署", "命令", "run ")) else "write"
    elif tools:
        side_effect = "read"

    if images:
        intent = "vision"
    elif side_effect in ("write", "execute"):
        intent = "execute" if side_effect == "execute" else "write"
    elif deep:
        intent = "decision" if decision else "research"
    elif tools:
        intent = "tool_read"
    elif create:
        intent = "create"
    else:
        intent = "chat"

    complexity = 1
    complexity += 1 if tools else 0
    complexity += 1 if deep else 0
    complexity += 1 if side_effect in ("write", "execute") else 0
    complexity += 1 if multi else 0
    complexity = max(1, min(5, complexity))

    output_type = "text"
    if side_effect in ("write", "execute"):
        output_type = "file_or_action"
    elif create:
        output_type = "artifact"
    elif decision:
        output_type = "decision"
    elif intent in ("research", "tool_read"):
        output_type = "research"

    explicit = str(c.get("engine") or c.get("arch_engine") or "").strip()
    budget = str(c.get("budget_mode") or "balanced")
    pure_chat = (intent == "chat" and side_effect == "none" and not images
                 and not tools and not deep and not create
                 and not explicit)
    return {
        "schema": PROFILE_SCHEMA,
        "task": text[:4000],
        "intent": intent,
        "side_effect": side_effect,
        "complexity": complexity,
        "evidence_need": bool(evidence),
        "uncertainty": bool(uncertain),
        "output_type": output_type,
        "requires_tools": bool(tools),
        "write_intent": bool(write),
        "vision": bool(images),
        "explicit_engine": explicit,
        "budget_mode": budget,
        "pure_chat": bool(pure_chat),
        "signals": [
            "deep" if deep else "",
            "tools" if tools else "",
            "write" if write else "",
            "multi" if multi else "",
            "images" if images else "",
        ],
    }
