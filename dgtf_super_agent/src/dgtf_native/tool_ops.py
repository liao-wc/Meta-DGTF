# -*- coding: utf-8 -*-
"""Tool operations executed inside the DGTF native runtime.

This is not a second scheduler: the native LayerScheduler owns the run; a
NativeToolExecutor calls these operations during layer execution and feeds
the resulting evidence back into the layer context.
"""
from __future__ import annotations

import json

from ..clock import now_line


def _msg_content(msg) -> str:
    if isinstance(msg, dict):
        return str(msg.get("content") or "")
    return str(getattr(msg, "content", "") or "")


def _msg_calls(msg) -> list:
    return list(getattr(msg, "tool_calls", None) or [])


def search_fn(allow_web):
    if not allow_web:
        return None
    try:
        from .. import web_search as _ws
        return lambda q, n=5: _ws.search(q, max_results=n)
    except Exception:
        return None


def external_tools():
    try:
        from ..executor_port import _official_tools
        return _official_tools()
    except Exception:
        return None


def run_tool_operations(task, llm, root, permission, allow_web=True,
                        max_tool_steps=6, emit=None) -> tuple:
    from ..autonomous import WorkspaceTools
    tools = WorkspaceTools(root, permission=permission,
                           search_fn=search_fn(allow_web),
                           external_tools=external_tools())
    system = ("你是 Super Agent 的 DGTF 原生操作员。需要真实文件/命令/网络时"
              "调用工具；拿到证据后给出直接结论，不要描述过程。")
    system += (chr(10) * 2) + now_line()
    msgs = [{"role": "system", "content": system},
            {"role": "user", "content": str(task or "")}]
    evidence = []
    answer = ""
    for _i in range(max(2, int(max_tool_steps or 6))):
        try:
            r = llm.chat(msgs, temperature=0.2, max_tokens=1200,
                         tools=tools.specs(), thinking="enabled",
                         reasoning_effort="high")
        except Exception:
            break
        calls = _msg_calls(r)
        content = _msg_content(r)
        if not calls:
            answer = content.strip()
            break
        if content:
            answer = content.strip()
        msgs.append({
            "role": "assistant", "content": content,
            "tool_calls": [{"id": str(getattr(x, "id", "")),
                            "type": "function",
                            "function": {"name": str(getattr(
                                getattr(x, "function", None), "name", "")),
                                "arguments": str(getattr(
                                    getattr(x, "function", None), "arguments",
                                    "{}") or "{}")}}
                           for x in calls]})
        for call in calls:
            fn = getattr(call, "function", None)
            name = str(getattr(fn, "name", "") or "")
            raw = str(getattr(fn, "arguments", "") or "{}")
            try:
                args = json.loads(raw) if raw.strip() else {}
            except Exception:
                args = {}
            if emit:
                try:
                    emit({"type": "tool_call", "tool": name, "args": args})
                except Exception:
                    pass
            try:
                res = tools.call(name, args)
            except Exception as exc:  # noqa: BLE001
                res = {"ok": False, "error": "%s: %s"
                       % (type(exc).__name__, str(exc)[:120])}
            try:
                out = json.dumps(res, ensure_ascii=False)[:6000]
            except Exception:
                out = str(res)[:6000]
            msgs.append({"role": "tool",
                         "tool_call_id": str(getattr(call, "id", "")),
                         "content": out})
            evidence.append({"title": "tool:" + name,
                             "url": "tool://" + name,
                             "claim": out[:1200], "date": ""})
    if not answer:
        for m in reversed(msgs):
            if m.get("role") == "assistant" and m.get("content"):
                answer = str(m["content"]).strip()
                break
    return answer, evidence


class NativeToolExecutor:
    """LayerExecutor wrapper: executes tools once inside layer 1, then
    delegates to the normal contract validator/LLM layer executor."""
    def __init__(self, base, llm, root, permission, allow_web=True,
                 max_tool_steps=6, emit=None):
        self.base = base
        self.llm = llm
        self.root = root
        self.permission = permission
        self.allow_web = allow_web
        self.max_tool_steps = max_tool_steps
        self.emit = emit
        self.done = False
        self.tool_answer = ""
        self.evidence = []

    def execute(self, entry, context):
        ctx = dict(context or {})
        if not self.done and str(entry) == "1":
            self.done = True
            try:
                ans, ev = run_tool_operations(
                    str(ctx.get("question") or ""), self.llm, self.root,
                    self.permission, self.allow_web, self.max_tool_steps,
                    emit=self.emit)
                self.tool_answer = ans
                self.evidence = ev
                if ev:
                    ctx["evidence"] = list(ctx.get("evidence") or []) + ev
                if ans:
                    ctx["question"] = (str(ctx.get("question") or "")
                                       + "\n\n工具操作结果（参考）：\n"
                                       + ans[:3000])
            except Exception:
                pass
        return self.base.execute(entry, ctx)
