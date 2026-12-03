# -*- coding: utf-8 -*-
"""Deterministic preflight: App-control intents and execution routing.

Extracted from server._super_agent_app_action / closed_loop.classify_executor.
No IO, no LLM; safe to call before the 11-layer pipeline.
"""
from __future__ import annotations

import re

_EXEC_HINTS = (
    "执行", "运行", "命令", "终端", "shell", "bash", "跑", "构建", "编译",
    "部署", "测试", "修复", "实现", "修改", "写入", "创建", "删除", "重构",
    "检查", "验证", "读取", "搜索", "项目", "代码", "配置", "日志", "调度",
    "git", "接口",
)


def app_action(task: str):
    t = str(task or "").strip()
    if not t:
        return None
    # ★ 2026-11-23：带 URL / 网页抓取的任务不是 App 控制，交给 SA 直连能力。
    if re.search(r"https?://", t) or any(k in t for k in (
            "网页", "网站", "抓取", "访问 http", "打开 http", "下载 http")):
        return None
    if "暂停目标" in t or "暂停 DSH 目标" in t or "暂停DSH目标" in t:
        return {"name": "goal_pause", "label": "暂停 DSH 目标"}
    if "恢复目标" in t or "继续目标" in t or "恢复 DSH 目标" in t or "恢复DSH目标" in t:
        return {"name": "goal_resume", "label": "恢复 DSH 目标"}
    target = ""
    try:
        from dgtf_engine.sa.arch import app_ops
        target = app_ops.detect_view(t)
    except Exception:
        target = ""
    for key, value in (
            ("Super Agent 配置", "view-agent-config"),
            ("super agent 配置", "view-agent-config"),
            ("SuperAgent配置", "view-agent-config"),
            ("Super Agent 面板", "view-agent"),
            ("Super Agent", "view-agent"),
            ("SA 面板", "view-agent"),
            ("SA面板", "view-agent"),
            ("SA 控制台", "view-agent"),
            ("SA控制台", "view-agent"),
            ("SA 总控", "view-agent-config"),
            ("SA总控", "view-agent-config"),
            ("DSH", "view-chat"),
            ("对话", "view-chat"),
            ("工作台", "view-chat"),
            ("历史", "view-chats"),
            ("资料库", "view-lib"),
            ("备份", "view-backup")):
        if not target and key in t:
            target = value
            break
    if re.search(r"(打开|切换|进入|显示|回到|接管)", t):
        # 有明确目标时先给 open；runtime 自己会追加 refresh 形成 linked。
        if target:
            return {"name": "open_sheet", "target": target,
                    "label": "打开 App 视图"}
        if "刷新" in t or "刷新全部" in t:
            return {"name": "refresh_all", "label": "刷新 App 全部数据"}
    if "接管APP" in t.upper().replace(" ", "") or "接管 APP" in t:
        return {"name": "open_sheet", "target": "view-agent-config",
                "label": "进入 Super Agent 总控"}
    if "刷新全部" in t or ("刷新" in t and "App" in t):
        return {"name": "refresh_all", "label": "刷新 App 全部数据"}
    return None


def classify_executor(task: str, dsh_available: bool = True) -> tuple:
    text = str(task or "").lower()
    needs_exec = any(k.lower() in text for k in _EXEC_HINTS)
    if needs_exec and dsh_available:
        return "dsh", "需要执行且 DSH 可用"
    return "local", "本地引擎/本地自主"


def intent(task: str, dsh_available: bool = True) -> dict:
    """One deterministic preflight result consumed by L2/L4."""
    act = app_action(task)
    if act:
        return {"kind": "app_action", "action": act,
                "executor": "app_action", "mode": "app_action",
                "reason": "deterministic_app_action"}
    executor, why = classify_executor(task, dsh_available)
    return {"kind": "task" if executor == "dsh" else "chat",
            "action": None, "executor": executor,
            "mode": "auto", "reason": why}
