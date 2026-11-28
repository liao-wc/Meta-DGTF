# -*- coding: utf-8 -*-
"""Desktop MCP server: expose SA desktop eyes/hands over MCP stdio.

Tools: windows / focus / click / type / capture / ocr / app_launch / shell.
"""
from __future__ import annotations

import json
import sys

TOOLS = []
DISPATCH = {}


def _tool(name, desc, props, required=()):
    return {"name": name, "description": desc,
            "inputSchema": {"type": "object", "properties": props,
                             "required": list(required)}}


def _out(text):
    return {"content": [{"type": "text", "text": str(text)[:20000]}]}


def _sa(task):
    from .dgtf_arch import action_governor as ag
    from pathlib import Path
    r = ag.handle(task, {"permission": "danger-full-access",
                        "session_id": "mcp-desktop",
                        "root": str(Path(".").resolve())})
    if not r:
        return {"ok": False, "error": "not_handled", "task": task}
    ans = str(r.get("answer") or "")
    stop = str(r.get("stop_reason") or "")
    approval = (stop == "approval_required" or "已暂停执行" in ans
                or "确认请回复" in ans)
    return {"ok": bool(r.get("ok")) and not approval,
            "approval_required": approval, "answer": ans, "stop": stop}


def _windows(args):
    return _sa("窗口列表")


def _focus(args):
    title = str(args.get("title") or "").strip()
    if not title:
        return {"ok": False, "error": "title_required"}
    return _sa("聚焦窗口 " + title)


def _click(args):
    return _sa("点击 %d,%d" % (int(args.get("x") or 0),
                                 int(args.get("y") or 0)))


def _type(args):
    return _sa("输入文字：" + str(args.get("text") or ""))


def _exec(tool, tool_args):
    from .dgtf_arch import action_governor as ag
    from pathlib import Path
    ok, text, _ev, _a, _r = ag._exec(
        tool, tool_args, {"permission": "danger-full-access",
                          "session_id": "mcp-desktop",
                          "root": str(Path(".").resolve())})
    return {"ok": bool(ok), "answer": text}


def _capture(args):
    path = str(args.get("path") or "").strip()
    return _exec("screen_capture", {"path": path} if path else {})


def _ocr(args):
    path = str(args.get("path") or "").strip()
    return _exec("screen_ocr", {"path": path} if path else {})


def _app_launch(args):
    app = str(args.get("app") or "").strip()
    if not app:
        return {"ok": False, "error": "app_required"}
    return _sa("打开 " + app)


def _open_path(args):
    path = str(args.get("path") or "").strip()
    if not path:
        return {"ok": False, "error": "path_required"}
    import os
    try:
        os.startfile(path)
        return {"ok": True, "answer": "已打开：" + path}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": type(exc).__name__ + ": " + str(exc)[:200]}


def _close(args):
    title = str(args.get("title") or "").strip()
    if not title:
        return {"ok": False, "error": "title_required"}
    return _sa("关闭窗口 " + title)


def _hotkey(args):
    keys = args.get("keys") or ""
    if isinstance(keys, list):
        keys = "+".join(str(x) for x in keys)
    keys = str(keys).strip()
    if not keys:
        return {"ok": False, "error": "keys_required"}
    return _sa("按键 " + keys)


def _shell(args):
    cmd = str(args.get("command") or "").strip()
    if not cmd:
        return {"ok": False, "error": "command_required"}
    return _sa("运行命令：" + cmd)


def _register():
    rows = [
        ("desktop_windows", "列出本机窗口", {}, (), _windows),
        ("desktop_focus", "聚焦/激活窗口", {"title": {"type": "string"}},
         ("title",), _focus),
        ("desktop_click", "鼠标点击屏幕坐标",
         {"x": {"type": "integer"}, "y": {"type": "integer"}},
         ("x", "y"), _click),
        ("desktop_type", "在当前焦点输入文本", {"text": {"type": "string"}},
         ("text",), _type),
        ("desktop_capture", "截屏（可保存路径）",
         {"path": {"type": "string"}}, (), _capture),
        ("desktop_ocr", "对截图做 OCR", {"path": {"type": "string"}},
         (), _ocr),
        ("desktop_app_launch", "启动本机应用", {"app": {"type": "string"}},
         ("app",), _app_launch),
        ("desktop_open_path", "用关联应用打开文件/目录",
         {"path": {"type": "string"}}, ("path",), _open_path),
        ("desktop_close", "关闭窗口", {"title": {"type": "string"}},
         ("title",), _close),
        ("desktop_hotkey", "键盘热键",
         {"keys": {"type": "array", "items": {"type": "string"}}},
         ("keys",), _hotkey),
        ("desktop_shell", "运行本机命令",
         {"command": {"type": "string"}}, ("command",), _shell),
    ]
    for name, desc, props, req, fn in rows:
        TOOLS.append(_tool(name, desc, props, req))
        DISPATCH[name] = fn


_register()


def _reply(obj):
    sys.stdout.write(json.dumps(obj, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def main():
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except Exception:
            continue
        mid = msg.get("id")
        method = str(msg.get("method") or "")
        params = msg.get("params") or {}
        if method == "initialize":
            _reply({"jsonrpc": "2.0", "id": mid, "result": {
                "protocolVersion": "2024-11-05",
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "meta-dgtf-desktop",
                                 "version": "0.1.0"}}})
        elif method == "notifications/initialized":
            continue
        elif method == "tools/list":
            _reply({"jsonrpc": "2.0", "id": mid,
                    "result": {"tools": TOOLS}})
        elif method == "tools/call":
            name = str(params.get("name") or "")
            args = params.get("arguments") or {}
            fn = DISPATCH.get(name)
            if fn is None:
                _reply({"jsonrpc": "2.0", "id": mid,
                        "error": {"code": -32602,
                                  "message": "unknown tool: " + name}})
                continue
            try:
                _reply({"jsonrpc": "2.0", "id": mid,
                        "result": _out(json.dumps(fn(args),
                                                  ensure_ascii=False))})
            except Exception as exc:  # noqa: BLE001
                _reply({"jsonrpc": "2.0", "id": mid,
                        "result": {"content": [{"type": "text",
                                                   "text": "error: " + str(exc)[:300]}],
                                   "isError": True}})
        elif method == "resources/list":
            _reply({"jsonrpc": "2.0", "id": mid,
                    "result": {"resources": []}})
        elif method == "prompts/list":
            _reply({"jsonrpc": "2.0", "id": mid,
                    "result": {"prompts": []}})
        elif mid is not None:
            _reply({"jsonrpc": "2.0", "id": mid,
                    "error": {"code": -32601,
                              "message": "unsupported: " + method}})


if __name__ == "__main__":
    main()