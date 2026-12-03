# -*- coding: utf-8 -*-
"""Capability escalation: if a cheap route cannot obtain a capability,
re-run the same task through the tool execution plane instead of stopping."""
from __future__ import annotations

import copy
import re

from dgtf_engine.sa.arch import symbolic

_REFUSAL = ("无法读取", "无法获取", "无法访问", "无法联网", "不能联网",
            "没有权限", "没有工具", "无法执行", "不能执行", "无法提供",
            "没有时钟", "无法读取时钟", "不能读取时钟", "不知道当前",
            "我没有实时", "无法实时", "没有实时")
_TOOL_NEED = ("今天", "日期", "现在", "几点", "当前", "实时", "最新", "天气",
              "新闻", "股价", "汇率", "搜索", "读取", "查看", "文件", "目录",
              "代码", "运行", "执行", "命令", "测试", "安装", "下载", "网页",
              "链接", "http", "readme", "git", "date", "time")
_ENGINES_NO_ESCALATE = ("agent_loop", "dgtf_native", "dry")


def is_full(ctx: dict = None) -> bool:
    c = dict(ctx or {})
    return (str(c.get("autonomy") or c.get("autonomy_mode") or "").lower()
            in ("full", "takeover", "unrestricted", "open")
            or str(c.get("permission") or "").lower()
            in ("full", "danger-full-access", "unrestricted"))


def should_escalate(result: dict, task: str, ctx: dict = None) -> bool:
    if not is_full(ctx):
        return False
    name = str((result or {}).get("name") or "")
    if name in _ENGINES_NO_ESCALATE:
        return False
    answer = str((result or {}).get("answer") or "")
    ok = bool((result or {}).get("ok"))
    low = str(task or "").lower()
    tool_need = any(w in low for w in _TOOL_NEED)
    refused = any(w in answer for w in _REFUSAL)
    empty = not answer.strip()
    if not (tool_need or refused or empty):
        return False
    return (not ok) or refused or empty or tool_need


def escalated_plan(exec_plan: dict) -> dict:
    plan = copy.deepcopy(exec_plan or {})
    plan["engine"] = "agent_loop"
    plan["route"] = list(symbolic.ROUTE_PRESETS["tools"])
    plan["dispatch_plan"] = {}
    req = dict(plan.get("request") or {})
    req["task"] = str(req.get("task") or "")
    plan["request"] = req
    return plan


def escalated_ctx(ctx: dict = None) -> dict:
    c = dict(ctx or {})
    c["permission"] = "workspace-write"
    c["autonomy"] = "full"
    c["allow_web"] = True
    c["allowed_tools"] = list(c.get("allowed_tools") or ["*"])
    return c
