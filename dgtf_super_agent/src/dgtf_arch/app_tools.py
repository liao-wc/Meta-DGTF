# -*- coding: utf-8 -*-
"""LLM + App 控制工具：自然语言 -> 结构化 App 动作。

设计是混合式：
  · 明确短句仍走 deterministic preflight（零成本、零幻觉）；
  · 模糊/复合 App 控制请求走 LLM tool calling；
  · 工具结果必须通过白名单校验，模型不能直接执行任意 shell。
"""
from __future__ import annotations

import json

from . import app_ops

ALLOWED_SHEETS = tuple(sorted(app_ops.VIEWS.keys()))

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "open_sheet",
            "description": "打开/切换 App 的某个页面视图",
            "parameters": {
                "type": "object",
                "properties": {
                    "target": {"type": "string", "enum": list(ALLOWED_SHEETS)},
                },
                "required": ["target"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "refresh_all",
            "description": "刷新 App 全部数据",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "goal_control",
            "description": "暂停或恢复当前 DSH/SA 目标",
            "parameters": {
                "type": "object",
                "properties": {
                    "action": {"type": "string", "enum": ["pause", "resume"]},
                },
                "required": ["action"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "run_command",
            "description": "执行只读/验证类白名单命令（非任意 shell）",
            "parameters": {
                "type": "object",
                "properties": {
                    "command": {"type": "string"},
                },
                "required": ["command"],
            },
        },
    },
]


# ★ 页面全覆盖 + 受控 App 操作（参考 Tool Registry / Candidate Builder 分层）。
TOOLS = list(TOOLS) + app_ops.openai_tools()


def looks_like_app_control(task: str) -> bool:
    t = str(task or "")
    hints = ("面板", "界面", "视图", "打开", "切换", "切到", "刷新",
             "控制", "执行命令", "运行命令")
    if any(h in t for h in hints):
        return True
    return bool(app_ops.detect_view(t)) or bool(app_ops.detect_operation(t)[0])


def _call_name(call) -> str:
    fn = getattr(call, "function", None)
    return str(getattr(fn, "name", "") or "")


def _call_args(call) -> dict:
    fn = getattr(call, "function", None)
    raw = getattr(fn, "arguments", "") or "{}"
    if isinstance(raw, dict):
        return raw
    try:
        d = json.loads(str(raw))
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def validate_tool_call(name: str, args: dict) -> dict:
    if name in ("open_view", "open_sheet"):
        if name == "open_view":
            target = str((args or {}).get("view") or "")
        else:
            target = str((args or {}).get("target") or "")
        if target not in app_ops.VIEWS:
            return {"ok": False, "error": "bad_target", "target": target}
        return {"ok": True, "action": {
            "name": "open_sheet", "target": target,
            "label": "打开 " + app_ops.VIEWS[target]["title"]}}
    if name == "app_read":
        try:
            return {"ok": True, "action": app_ops.read_action(
                str((args or {}).get("path") or ""))}
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "error": "bad_read_path",
                    "detail": str(exc)[:120]}
    if name == "app_operation":
        return app_ops.ToolRegistry().validate_operation(
            str((args or {}).get("operation") or ""),
            dict((args or {}).get("args") or {}))
    if name == "open_sheet":
        target = str((args or {}).get("target") or "")
        if target not in ALLOWED_SHEETS:
            return {"ok": False, "error": "bad_target", "target": target}
        return {"ok": True, "action": {"name": "open_sheet", "target": target,
                                       "label": "打开 App 视图"}}
    if name == "refresh_all":
        return {"ok": True, "action": {"name": "refresh_all",
                                       "label": "刷新 App 全部数据"}}
    if name == "goal_control":
        act = str((args or {}).get("action") or "")
        if act not in ("pause", "resume"):
            return {"ok": False, "error": "bad_action"}
        return {"ok": True, "action": {"name": "goal_" + act,
                                       "label": ("暂停" if act == "pause" else "恢复")
                                                + " DSH 目标"}}
    if name == "run_command":
        from .. import executor_port
        cmd = str((args or {}).get("command") or "")
        ok, why, argv = executor_port.resolve_cmd({"cmd": cmd})
        if not ok:
            return {"ok": False, "error": why, "command": cmd}
        return {"ok": True, "action": {"name": "run_command", "command": cmd,
                                       "argv": argv, "label": "白名单命令"}}
    return {"ok": False, "error": "unknown_tool", "name": name}


def plan_with_llm(task: str, llm, *, max_actions: int = 4,
                  execute_commands: bool = False,
                  max_rounds: int = 1) -> dict:
    """让 LLM 选择 App 工具；支持有限多轮 tool result 反馈。"""
    system = ("你是 Meta-DGTF App 控制工具路由器。只有用户要求操作 App 界面/"
              "刷新/暂停恢复目标/执行白名单命令时才调用工具；普通问答不要调用。"
              "工具参数必须严格符合 schema；open_sheet target 只能是允许枚举。")
    messages = [{"role": "system", "content": system},
                {"role": "user", "content": str(task or "")}]
    actions, errors = [], []
    rounds = 0
    try:
        for _r in range(max(1, min(4, int(max_rounds or 1)))):
            rounds += 1
            msg = llm.chat(messages, temperature=0.0, max_tokens=300,
                           tools=TOOLS, tool_choice="auto")
            calls = list(getattr(msg, "tool_calls", []) or [])
            if not calls:
                break
            assistant = {"role": "assistant",
                         "content": str(getattr(msg, "content", "") or ""),
                         "tool_calls": []}
            for c in calls[:max(1, int(max_actions or 4))]:
                name = _call_name(c)
                args = _call_args(c)
                call_id = str(getattr(c, "id", "") or ("call-" + name))
                assistant["tool_calls"].append({
                    "id": call_id, "type": "function",
                    "function": {"name": name,
                                 "arguments": json.dumps(args, ensure_ascii=False)}})
                res = validate_tool_call(name, args)
                if res.get("ok"):
                    if res["action"] not in actions:
                        actions.append(res["action"])
                else:
                    errors.append(res)
            messages.append(assistant)
            for c in calls[:max(1, int(max_actions or 4))]:
                call_id = str(getattr(c, "id", "") or "call-unknown")
                messages.append({"role": "tool", "tool_call_id": call_id,
                                 "content": json.dumps({"ok": True,
                                                        "queued": True},
                                                       ensure_ascii=False)})
            if len(actions) >= max(1, int(max_actions or 4)):
                break
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": "llm:" + str(exc)[:300],
                "rounds": rounds}
    if not actions:
        return {"ok": False, "error": "no_valid_tool_call",
                "content": str(getattr(msg, "content", "") or "")[:300],
                "errors": errors}
    results = []
    for a in actions:
        if a.get("name") == "run_command":
            if execute_commands:
                from .. import executor_port
                detail = {}
                ok, note = executor_port.apply_action(
                    ".", {"op": "run_cmd", "cmd": a["command"]},
                    detail=detail)
                results.append({"ok": ok, "note": note, "detail": detail})
            else:
                results.append({"ok": True, "dry_run": True,
                                "command": a["command"]})
    return {"ok": True, "kind": "app_actions", "actions": actions,
            "results": results, "errors": errors, "rounds": rounds,
            "content": str(getattr(msg, "content", "") or "")[:300]}
