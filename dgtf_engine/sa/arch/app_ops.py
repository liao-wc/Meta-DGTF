# -*- coding: utf-8 -*-
"""App 操作注册表：把 App 页面与受控 API 操作变成 SA 可发现/可校验的工具。

参考工程实践（Tool Registry / Candidate Builder / Guardrail / Trace）：
- Registry 只声明工具、权限、风险、schema；
- Candidate Builder 按意图裁剪候选集，避免工具过多导致误选；
- Guardrail 在执行前校验参数和风险；
- 每次执行进入 ActionRuntime trace。
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field

from dgtf_engine.sa.arch import read_policy

# 所有真实 .sheet-page（与 index.html 对齐）。
VIEWS: dict[str, dict] = {
    "view-agent": {"title": "Super Agent 面板", "aliases": ["SA面板", "SA 面板", "SA控制台", "SA 总控", "Super Agent 面板", "状态页", "应用状态", "运行状态", "状态面板"]},
    "view-agent-config": {"title": "Super Agent 配置", "aliases": ["SA配置", "SA 配置", "Super Agent 配置", "配置", "配置页", "设置"]},
    "view-agent-feedback-form": {"title": "SA 反馈", "aliases": ["SA反馈", "SA 反馈", "反馈表"]},
    "view-chats": {"title": "历史对话", "aliases": ["历史对话", "会话库", "会话历史"]},
    "view-lib": {"title": "产物库", "aliases": ["产物库", "产物", "输出库"]},
    "view-local": {"title": "本地资料库", "aliases": ["本地资料库", "本地知识库", "资料库"]},
    "view-web": {"title": "联网检索库", "aliases": ["联网检索库", "联网库", "检索库"]},
    "view-external": {"title": "外部验证", "aliases": ["外部验证", "外部测试"]},
    "view-signoff": {"title": "人类签署", "aliases": ["人类签署", "签署", "签字"]},
    "view-backup": {"title": "备份恢复", "aliases": ["备份恢复", "备份", "恢复", "备份页", "恢复页"]},
    "view-outbox": {"title": "外部投递", "aliases": ["外部投递", "投递箱", "outbox"]},
    "dash-stats": {"title": "读数台", "aliases": ["读数台", "统计", "运行读数"]},
    # ★ 2026-11-28 运维：「最近跑过」没有独立页面 —— 内容由同一份读数台渲染
    #   （app.js 的 loadDash），index.html 里的 #dash-history 只是个空占位 div，
    #   直接 openSheet('dash-history') 什么也不会发生。这里加 target 把它路由到读数台，
    #   避免 SA 的「打开最近跑过」动作静默无效。
    "dash-history": {"title": "最近跑过", "aliases": ["最近跑过", "历史运行", "最近运行"],
                     "target": "dash-stats"},
    "adv-panel": {"title": "高级参数", "aliases": ["高级参数", "参数"]},
    "adv-group-page": {"title": "参数分组", "aliases": ["参数分组", "高级分组"]},
    "sa-viz": {"title": "SA 运行可视化",
               "aliases": ["运行态势", "深度可视化", "SA可视化", "可视化"]},
}

# 非视图操作；方法与路径必须来自 App 现有后端，不准模型自造。
OPS: dict[str, dict] = {
    "refresh_all": {"title": "刷新 App 全部数据", "aliases": ["刷新", "刷新全部", "重新加载"], "method": "INTERNAL", "risk": "low"},
    "close_sheet": {"title": "回到主对话", "aliases": ["回主对话", "回到主对话", "返回主对话", "关闭面板", "返回主界面"], "method": "INTERNAL", "risk": "low"},
    "backup_create": {"title": "创建备份", "aliases": ["创建备份", "备份一下"], "method": "POST", "path": "/api/backup/create", "risk": "medium", "required": ["password"], "sensitive": True},
    "backup_list": {"title": "备份列表", "aliases": ["备份列表", "查看备份"], "method": "GET", "path": "/api/backup/list", "risk": "low"},
    "backup_verify": {"title": "校验备份", "aliases": ["校验备份", "验证备份"], "method": "POST", "path": "/api/backup/verify", "risk": "low", "required": ["name", "password"], "sensitive": True},
    "backup_restore": {"title": "恢复备份", "aliases": ["恢复备份", "还原备份"], "method": "POST", "path": "/api/backup/restore", "risk": "critical", "required": ["name", "password", "confirm"], "sensitive": True, "confirm": True},
    "signoff_sign": {"title": "人类签署", "aliases": ["签署", "签字"], "method": "POST", "path": "/api/signoff/sign", "risk": "critical", "required": ["run_id", "reviewer", "password"], "sensitive": True, "confirm": True},
    "app_restart": {"title": "重启 App", "aliases": ["重启App", "重启应用", "重启"], "method": "POST", "path": "/api/app/restart", "risk": "critical", "required": ["confirm"], "confirm": True},
    "app_update_check": {"title": "检查 App 更新", "aliases": ["检查更新", "更新检查"], "method": "GET", "path": "/api/app/update-check", "risk": "low"},
    "feedback_submit": {"title": "提交 SA 反馈", "aliases": ["提交反馈", "反馈"], "method": "POST", "path": "/api/sa/feedback", "risk": "low", "required": ["run_id", "rating"]},
    "read_status": {"title": "读取 App 状态", "aliases": ["运行状态", "App状态", "健康状态"], "method": "GET", "path": "/api/agent/status", "risk": "low"},
    "read_health": {"title": "健康检查", "aliases": ["健康检查", "health"], "method": "GET", "path": "/api/health", "risk": "low"},
    "read_dashboard": {"title": "读取仪表盘", "aliases": ["仪表盘", "dashboard"], "method": "GET", "path": "/api/dashboard", "risk": "low"},
    "read_sessions": {"title": "读取会话列表", "aliases": ["会话列表", "sessions"], "method": "GET", "path": "/api/agent/sessions", "risk": "low"},
    "read_outputs": {"title": "读取产物列表", "aliases": ["产物列表", "outputs"], "method": "GET", "path": "/api/outputs", "risk": "low"},
    "cache_stats": {"title": "LLM 缓存统计", "aliases": ["缓存统计", "cache"], "method": "GET", "path": "/api/llm/cache_stats", "risk": "low"},
    "cache_clear": {"title": "清空 LLM 缓存", "aliases": ["清空缓存", "清理缓存"], "method": "POST", "path": "/api/llm/cache_clear", "risk": "medium"},
    "signoff_pending": {"title": "待签署列表", "aliases": ["待签署", "签署列表"], "method": "GET", "path": "/api/signoff/pending", "risk": "low"},
    "app_version": {"title": "App 版本", "aliases": ["版本号", "App版本"], "method": "GET", "path": "/api/app/version", "risk": "low"},
    "readout_latest": {"title": "最新读数", "aliases": ["读数", "最新读数"], "method": "GET", "path": "/api/readout/latest", "risk": "low"},
    "logs_tail": {"title": "运行日志", "aliases": ["日志", "运行日志"], "method": "GET", "path": "/api/logs", "risk": "low"},
    "metrics_read": {"title": "运行指标", "aliases": ["指标", "metrics"], "method": "GET", "path": "/api/metrics", "risk": "low"},
    "backends_read": {"title": "后端列表", "aliases": ["后端列表", "backends"], "method": "GET", "path": "/api/agent/backends", "risk": "low"},
    "skills_read": {"title": "技能列表", "aliases": ["技能列表", "skills"], "method": "GET", "path": "/api/agent/skills", "risk": "low"},
    "schedules_read": {"title": "调度列表", "aliases": ["调度列表", "定时任务"], "method": "GET", "path": "/api/agent/schedules", "risk": "low"},
    "outbox_channels": {"title": "投递渠道", "aliases": ["投递渠道", "outbox渠道"], "method": "GET", "path": "/api/super_agent/outbox/channels", "risk": "low"},
    "queue_read": {"title": "任务队列", "aliases": ["任务队列", "队列"], "method": "GET", "path": "/api/agent/queue", "risk": "low"},
    "dsh_status_read": {"title": "DSH 状态", "aliases": ["DSH状态", "dsh状态"], "method": "GET", "path": "/api/dsh/current/status", "risk": "low"},
    "sa_cache": {"title": "SA 缓存状态", "aliases": ["SA缓存", "缓存状态"], "method": "GET", "path": "/api/sa/cache", "risk": "low"},
}

# 只读 GET 白名单；允许 SA 读取，但不允许模型自定义路径。
READ_PREFIXES = (
    "/api/status", "/api/health", "/api/dashboard", "/api/agent/sessions",
    "/api/agent/status", "/api/agent/config", "/api/agent/capabilities",
    "/api/agent/skills", "/api/agent/backends", "/api/agent/stats",
    "/api/backup/list", "/api/outputs", "/api/llm/cache_stats",
    "/api/signoff/pending", "/api/app/version", "/api/app/update-check",
    "/api/sa/cache",
    "/api/super_agent/health", "/api/super_agent/metrics",
    "/api/super_agent/outbox", "/api/super_agent/sources",
    "/api/super_agent/tickets", "/api/super_agent/sessions",
    "/api/readout/latest", "/api/logs", "/api/metrics",
    "/api/agent/backends", "/api/agent/skills", "/api/agent/schedules",
    "/api/agent/queue", "/api/super_agent/outbox/channels",
    "/api/dsh/current/status",
)


READ_DENY = ("shutdown", "restart", "delete", "remove", "kill", "exec",
             "apply", "sign", "approve", "cancel", "reset", "clear",
             "write", "import", "create", "restore", "download", "upload")


def read_action(path: str) -> dict:
    """把只读 GET 路径变成受控 app_read 动作（结构化权限模型）。"""
    cls = read_policy.classify(path)
    if not cls.get("ok"):
        raise ValueError(str(cls.get("error") or "not_allowlisted"))
    p = str(cls.get("path") or "")
    return {"name": "app_read", "path": p, "method": "GET",
            "risk": str(cls.get("risk") or "low"),
            "label": "读取 " + p}


def view_action(view: str) -> dict:
    if view not in VIEWS:
        raise ValueError("bad_view")
    meta = VIEWS[view]
    # target 可把「没有独立页面」的视图（如 dash-history）路由到承载它内容的页面。
    return {"name": "open_sheet", "target": meta.get("target") or view,
            "label": "打开 " + meta["title"]}


def op_action(op: str, args: dict | None = None) -> dict:
    if op not in OPS:
        raise ValueError("bad_op")
    meta = OPS[op]
    a = {"name": "app_operation", "operation": op,
         "label": meta["title"], "method": meta["method"],
         "path": meta.get("path") or "", "args": dict(args or {}),
         "risk": meta.get("risk") or "low",
         "required": list(meta.get("required") or []),
         "sensitive": bool(meta.get("sensitive")),
         "confirm": bool(meta.get("confirm"))}
    return a


def detect_view(task: str) -> str:
    t = str(task or "")
    # 最长别名优先，避免「SA配置」被「SA面板」抢先。
    rows = []
    for vid, meta in VIEWS.items():
        for al in meta.get("aliases") or []:
            if al and al in t:
                rows.append((len(al), vid))
    if not rows:
        return ""
    rows.sort(reverse=True)
    return rows[0][1]


def detect_operation(task: str) -> tuple[str, dict]:
    t = str(task or "")
    rows = []
    for op, meta in OPS.items():
        for al in meta.get("aliases") or []:
            if al and al in t:
                rows.append((len(al), op))
    if not rows:
        return "", {}
    rows.sort(reverse=True)
    return rows[0][1], {}


@dataclass
class ToolRegistry:
    """候选裁剪 + 白名单校验 + 性能统计入口。"""
    stats: object = None
    candidates_limit: int = 8

    def candidates(self, task: str) -> list[dict]:
        t = str(task or "")
        rows = []
        for vid, meta in VIEWS.items():
            score = 0.0
            for al in meta.get("aliases") or []:
                if al and al in t:
                    score = max(score, 1.0 if len(al) >= 2 else 0.8)
            if score:
                rows.append({"name": "open_sheet", "target": vid,
                             "score": round(score, 3),
                             "title": meta["title"]})
        for op, meta in OPS.items():
            score = 0.0
            for al in meta.get("aliases") or []:
                if al and al in t:
                    score = max(score, 1.0 if len(al) >= 2 else 0.8)
            if score:
                rows.append({"name": "app_operation", "operation": op,
                             "score": round(score, 3),
                             "title": meta["title"]})
        rows.sort(key=lambda x: -x["score"])
        return rows[:max(1, int(self.candidates_limit or 8))]

    def validate_operation(self, op: str, args: dict) -> dict:
        if op not in OPS:
            return {"ok": False, "error": "unknown_operation"}
        meta = OPS[op]
        if meta.get("method") == "GET" and not str(
                meta.get("path") or "").startswith(READ_PREFIXES):
            return {"ok": False, "error": "path_not_allowed"}
        for k in meta.get("required") or []:
            if not str((args or {}).get(k) or "").strip():
                return {"ok": False, "error": "missing_arg", "arg": k}
        return {"ok": True, "action": op_action(op, args)}

    def validate_read(self, path: str) -> bool:
        return any(str(path or "").startswith(p) for p in READ_PREFIXES)


def openai_tools() -> list[dict]:
    """给 LLM 的候选工具 schema；视图用 enum 收敛。"""
    return [
        {"type": "function", "function": {
            "name": "open_view",
            "description": "打开 App 的页面视图（所有真实页面）",
            "parameters": {"type": "object", "properties": {
                "view": {"type": "string", "enum": sorted(VIEWS.keys())}},
                "required": ["view"]}}},
        {"type": "function", "function": {
            "name": "app_operation",
            "description": "执行受控 App 操作：备份/反馈/读取状态/缓存等",
            "parameters": {"type": "object", "properties": {
                "operation": {"type": "string", "enum": sorted(OPS.keys())},
                "args": {"type": "object", "additionalProperties": True}},
                "required": ["operation"]}}},
        {"type": "function", "function": {
            "name": "app_read",
            "description": "读取任意只读 App API（GET，禁写/禁危险路径）",
            "parameters": {"type": "object", "properties": {
                "path": {"type": "string",
                         "description": "以 /api/ 开头的只读路径"}},
                "required": ["path"]}}},
        {"type": "function", "function": {
            "name": "run_command",
            "description": "执行只读/验证类白名单命令（非任意 shell）",
            "parameters": {"type": "object", "properties": {
                "command": {"type": "string"}},
                "required": ["command"]}}},
    ]
