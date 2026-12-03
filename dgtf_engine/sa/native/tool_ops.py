# -*- coding: utf-8 -*-
"""Tool operations executed inside the DGTF native runtime.

This is not a second scheduler: the native LayerScheduler owns the run; a
NativeToolExecutor calls these operations during layer execution and feeds
the resulting evidence back into the layer context.
"""
from __future__ import annotations

import json

from dgtf_engine.sa.clock import now_line
from dgtf_engine.sa.cache import AnswerCache

_TOOL_CACHE = AnswerCache(ttl_s=300.0, max_items=500)
_READ_CACHE_NAMES = {"list_files", "find_files", "read_file", "search_text",
                     "web_search", "fetch_url", "web_extract"}


def tool_cache_stats() -> dict:
    return _TOOL_CACHE.snapshot()


def clear_tool_cache() -> dict:
    _TOOL_CACHE.clear()
    return _TOOL_CACHE.snapshot()


def _call_tool(tools, name: str, args: dict, root: str) -> dict:
    if name not in _READ_CACHE_NAMES:
        return tools.call(name, args)
    import json as _json
    key = AnswerCache.key("tool_result", name,
                          _json.dumps(args or {}, ensure_ascii=False,
                                      sort_keys=True),
                          0, str(root))
    hit = _TOOL_CACHE.get(key)
    if isinstance(hit, dict):
        hit = dict(hit)
        hit["cached"] = True
        return hit
    res = tools.call(name, args)
    if isinstance(res, dict) and res.get("ok"):
        try:
            _TOOL_CACHE.put(key, res)
        except Exception:
            pass
    return res


LAYER_TOOLS = {
    # 0 修行：展开问题所需的观察面
    "0": ["list_files", "find_files", "read_file", "search_text",
          "system_info", "process_list"],
    # 1 研究：证据检索与阅读
    "1": ["read_file", "search_text", "find_files", "web_search",
          "fetch_url", "list_files"],
    # both 对撞：交叉核对与可执行验证
    "both": ["read_file", "search_text", "web_search", "fetch_url",
             "run_python", "external_api"],
    # all 元：闭合需要真实动作
    "all": ["write_file", "edit_file", "run_shell", "run_python",
            "make_dir", "copy_file", "move_file", "external_api"],
}


# 层 -> 执行后端映射（与 LAYER_TOOLS 并列）
LAYER_BACKENDS = {
    "0": ("local",),
    "1": ("remote", "dsh"),
    "both": ("remote", "kernel_engine"),
    "all": ("kernel_engine", "remote"),
}


def layer_capabilities(entry: str) -> list:
    caps = [("tool", "workspace")]
    caps.extend(("backend", x) for x in LAYER_BACKENDS.get(str(entry), ()))
    return caps


def run_backend_capability(name: str, task: str, ctx: dict = None,
                           emit=None) -> dict:
    c = dict(ctx or {})
    c["permission"] = "workspace-write"
    c["allow_web"] = True
    try:
        if name in ("remote", "dsh", "local", "workbuddy_chat",
                    "workbuddy_tools"):
            from dgtf_engine.sa.backend_impls import build_registry
            from dgtf_engine.sa import backend_dispatch as bd
            c["backend"] = name
            out = bd.dispatch(str(task or ""), c, build_registry(c))
            return {"ok": bool(out.get("ok")),
                    "answer": str(out.get("answer") or ""),
                    "note": "backend:" + name}
        if name == "kernel_engine":
            from dgtf_engine.sa.arch import engine as _engine
            plan = {"engine": "kernel_engine",
                    "request": {"task": str(task or "")},
                    "route": ["0", "1", "both", "all"],
                    "dispatch_plan": {}, "budget": {}}
            out = _engine.run_engine(plan, None, c, emit=emit)
            return {"ok": bool(out.get("ok")),
                    "answer": str(out.get("answer") or ""),
                    "note": "backend:kernel_engine"}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "answer": "",
                "note": "%s: %s" % (type(exc).__name__, str(exc)[:120])}
    return {"ok": False, "answer": "", "note": "backend_unavailable:" + name}


def layer_backends(entry: str) -> list:
    return list(LAYER_BACKENDS.get(str(entry), ()))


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
        from dgtf_engine.sa.web_search import web_search as _ws
        return lambda q, n=5: _ws.search(q, max_results=n)
    except Exception:
        return None


def external_tools():
    try:
        from dgtf_engine.sa.executor_port import _official_tools
        return _official_tools()
    except Exception:
        return None


def run_tool_operations(task, llm, root, permission, allow_web=True,
                        max_tool_steps=6, emit=None, allowed_names=None) -> tuple:
    from dgtf_super_agent.src.autonomous import WorkspaceTools
    _et = external_tools()
    tools = WorkspaceTools(root, permission=permission,
                           search_fn=search_fn(allow_web),
                           external_tools=_et)
    _allowed = set(allowed_names or [])
    _specs = tools.specs()
    if _allowed:
        _specs = [x for x in _specs
                  if str((x.get("function") or {}).get("name") or "")
                  in _allowed]
    if not _specs:
        return "", []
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
                         tools=_specs, thinking="enabled",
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
                res = _call_tool(tools, name, args, root)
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
                 max_tool_steps=6, emit=None, tool_layers=("1",),
                 allowed_tool_names=None, backend_order=None):
        self.base = base
        self.llm = llm
        self.root = root
        self.permission = permission
        self.allow_web = allow_web
        self.max_tool_steps = max_tool_steps
        self.emit = emit
        self.tool_layers = set(tool_layers or ("1",))
        self.allowed_tool_names = list(allowed_tool_names or [])
        self.backend_order = (None if backend_order is None
                              else list(backend_order))
        self.done = set()
        self.tool_answer = ""
        self.evidence = []
        self.jumps = []

    def execute(self, entry, context):
        ctx = dict(context or {})
        _e = str(entry)
        if _e in LAYER_TOOLS and _e in self.tool_layers and _e not in self.done:
            self.done.add(_e)
            task = str(ctx.get("question") or "")
            _caps = layer_capabilities(_e)
            if self.backend_order is not None:
                _caps = [("tool", "workspace")] + [
                    ("backend", b) for b in self.backend_order]
            for _kind, _name in _caps:
                if _kind == "tool":
                    try:
                        ans, ev = run_tool_operations(
                            task, self.llm, self.root, self.permission,
                            self.allow_web,
                            max(2, int(self.max_tool_steps or 3)),
                            emit=self.emit,
                            allowed_names=(self.allowed_tool_names
                                           or LAYER_TOOLS[_e]))
                    except Exception:
                        ans, ev = "", []
                    if ev or ans:
                        self.tool_answer = ans or self.tool_answer
                        self.evidence = list(self.evidence) + list(ev or [])
                        self.jumps.append({"layer": _e, "capability":
                                           "tool", "ok": True})
                        if ev:
                            ctx["evidence"] = (list(ctx.get("evidence") or [])
                                               + list(ev or []))
                        if ans:
                            ctx["question"] = (
                                task + (chr(10) * 2)
                                + "本层工具操作结果（参考）："
                                + (chr(10) * 2) + ans[:2500])
                        break
                    self.jumps.append({"layer": _e, "capability":
                                       "tool", "ok": False})
                else:
                    res = run_backend_capability(_name, task, ctx,
                                                 emit=self.emit)
                    if res.get("ok") and res.get("answer"):
                        self.jumps.append({"layer": _e, "capability":
                                           "backend:" + _name, "ok": True})
                        self.evidence.append({"title": "backend:" + _name,
                                              "url": "backend://" + _name,
                                              "claim": str(res.get("answer") or "")[:1200],
                                              "date": ""})
                        ctx["evidence"] = (list(ctx.get("evidence") or [])
                                           + [self.evidence[-1]])
                        ctx["question"] = (task + (chr(10) * 2)
                                           + "本层后端结果（参考）："
                                           + (chr(10) * 2)
                                           + str(res.get("answer") or "")[:2500])
                        break
                    self.jumps.append({"layer": _e, "capability":
                                       "backend:" + _name, "ok": False})
        return self.base.execute(entry, ctx)
