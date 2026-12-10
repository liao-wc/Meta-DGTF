# -*- coding: utf-8 -*-
"""Minimal MCP (Model Context Protocol) stdio client for Super Agent."""
import json
import os
import subprocess
import threading
import time
from pathlib import Path


class MCPError(RuntimeError):
    pass


class MCPClient:
    """One MCP server over stdio, JSON-RPC 2.0 line protocol."""

    def __init__(self, name, command, cwd=None, env=None, timeout=20,
                 sampling_fn=None, elicit_fn=None):
        self.name = str(name or "mcp")
        if isinstance(command, str):
            command = [command]
        self.command = [str(x) for x in (command or [])]
        self.cwd = str(cwd or ".")
        self.extra_env = dict(env or {})
        self.timeout = max(3, int(timeout or 20))
        self.proc = None
        self._id = 0
        self._lock = threading.Lock()
        self.tools = []
        self.sampling_fn = sampling_fn
        self.elicit_fn = elicit_fn

    def _write(self, obj):
        data = json.dumps(obj, ensure_ascii=False) + "\n"
        self.proc.stdin.write(data)
        self.proc.stdin.flush()

    def _read_response(self, want_id):
        deadline = time.time() + self.timeout
        while time.time() < deadline:
            line = self.proc.stdout.readline()
            if line == "":
                raise MCPError("mcp server exited: " + self.name)
            line = line.strip()
            if not line:
                continue
            try:
                msg = json.loads(line)
            except Exception:  # noqa: BLE001
                continue
            if msg.get("method"):
                self._handle_server_request(msg)
                continue
            if msg.get("id") == want_id:
                if msg.get("error"):
                    raise MCPError(str(msg["error"]))
                return msg.get("result") or {}
        raise MCPError("mcp timeout: " + self.name)

    def _handle_server_request(self, msg):
        mid = msg.get("id")
        method = str(msg.get("method") or "")
        if mid is None:
            return
        if method == "ping":
            self._write({"jsonrpc": "2.0", "id": mid, "result": {}})
            return
        if method == "elicitation/create":
            try:
                if self.elicit_fn is None:
                    raise MCPError("elicitation not configured")
                result = self.elicit_fn(msg.get("params") or {})
                self._write({"jsonrpc": "2.0", "id": mid, "result": result})
            except Exception as exc:  # noqa: BLE001
                self._write({"jsonrpc": "2.0", "id": mid, "error": {
                    "code": -32601, "message": str(exc)}})
            return
        if method == "sampling/createMessage":
            try:
                text = self._sample(msg.get("params") or {})
                self._write({"jsonrpc": "2.0", "id": mid, "result": {
                    "role": "assistant",
                    "content": {"type": "text", "text": str(text)},
                    "model": "deepseek-flash"}})
            except Exception as exc:  # noqa: BLE001
                self._write({"jsonrpc": "2.0", "id": mid, "error": {
                    "code": -32603, "message": str(exc)}})
            return
        self._write({"jsonrpc": "2.0", "id": mid, "error": {
            "code": -32601, "message": "method not supported: " + method}})

    def _sample(self, params):
        if self.sampling_fn is None:
            raise MCPError("sampling not configured")
        parts = []
        for m in (params.get("messages") or []):
            content = m.get("content")
            if isinstance(content, list):
                text = "\n".join(str(x.get("text") or "") for x in content
                                  if isinstance(x, dict))
            elif isinstance(content, dict):
                text = str(content.get("text") or "")
            else:
                text = str(content or "")
            parts.append("%s: %s" % (m.get("role") or "user", text))
        return self.sampling_fn("\n".join(parts))

    def request(self, method, params=None):
        with self._lock:
            self._id += 1
            rid = self._id
            self._write({"jsonrpc": "2.0", "id": rid, "method": method,
                         "params": params or {}})
            return self._read_response(rid)

    def notify(self, method, params=None):
        with self._lock:
            self._write({"jsonrpc": "2.0", "method": method,
                         "params": params or {}})

    def start(self):
        if not self.command:
            raise MCPError("empty command")
        env = dict(os.environ)
        env.update({str(k): str(v) for k, v in self.extra_env.items()})
        self.proc = subprocess.Popen(
            self.command, cwd=self.cwd, env=env,
            stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL, text=True, encoding="utf-8",
            errors="replace", bufsize=1,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        try:
            self.request("initialize", {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {"name": "super-agent", "version": "0.5.0"},
            })
            self.notify("notifications/initialized", {})
            result = self.request("tools/list", {})
            self.tools = list(result.get("tools") or [])
        except Exception:
            self.close()
            raise
        return self.tools

    def call_tool(self, tool_name, arguments, max_chars: int = 12000):
        result = self.request("tools/call", {
            "name": str(tool_name), "arguments": dict(arguments or {})})
        parts = []
        for item in (result.get("content") or []):
            if isinstance(item, dict) and item.get("type") == "text":
                parts.append(str(item.get("text") or ""))
            elif isinstance(item, dict):
                parts.append(json.dumps(item, ensure_ascii=False))
        if not parts:
            parts.append(json.dumps(result, ensure_ascii=False))
        out = "\n".join(parts)
        # 工具返回多段 content 时，第一段通常就是 JSON 载荷；
        # 直接把多段拼起来会破坏 JSON（截图带 image 段时尤其明显）。
        if len(parts) > 1 and str(parts[0]).lstrip().startswith(("{", "[")):
            out = str(parts[0])
        return {"ok": not bool(result.get("isError")),
                "output": out[:max(1000, int(max_chars or 12000))],
                "raw": result}

    def list_resources(self):
        out = self.request("resources/list", {})
        return list(out.get("resources") or [])

    def read_resource(self, uri):
        out = self.request("resources/read", {"uri": str(uri)})
        parts = []
        for item in (out.get("contents") or []):
            if isinstance(item, dict):
                parts.append(str(item.get("text") or item.get("blob") or ""))
        return {"ok": True, "output": "\n".join(parts)[:12000], "raw": out}

    def list_prompts(self):
        out = self.request("prompts/list", {})
        return list(out.get("prompts") or [])

    def get_prompt(self, name, arguments=None):
        out = self.request("prompts/get", {
            "name": str(name), "arguments": dict(arguments or {})})
        return {"ok": True, "output": json.dumps(out, ensure_ascii=False)[:12000],
                "raw": out}

    def close(self):
        p, self.proc = self.proc, None
        if p is None:
            return
        for _stream in (getattr(p, "stdin", None), getattr(p, "stdout", None),
                        getattr(p, "stderr", None)):
            try:
                if _stream:
                    _stream.close()
            except Exception:  # noqa: BLE001
                pass
        try:
            p.terminate()
            p.wait(timeout=3)
        except Exception:  # noqa: BLE001
            try:
                p.kill()
            except Exception:  # noqa: BLE001
                pass


def command_of(cfg: dict) -> list:
    """统一解析 MCP server 启动命令：command + args 拼接。"""
    cfg = dict(cfg or {})
    cmd = cfg.get("command") or []
    if isinstance(cmd, str):
        cmd = [cmd]
    out = [str(x) for x in cmd]
    out += [str(x) for x in (cfg.get("args") or [])]
    return out


def _safe(name):
    keep = []
    for ch in str(name):
        if ch.isalnum() or ch in "_-":
            keep.append(ch)
        else:
            keep.append("_")
    return "".join(keep)[:60]


def load_mcp_servers(path):
    p = Path(path)
    if not p.is_file():
        return {}
    data = json.loads(p.read_text(encoding="utf-8"))
    return dict(data.get("servers") or {})


def inventory(servers, timeout=10):
    """启动 MCP servers 并列出 tools/resources/prompts；失败只记该 server。"""
    rows = []
    clients = []
    for name, cfg in (servers or {}).items():
        cfg = dict(cfg or {})
        row = {"name": str(name), "ok": False, "tools": [], "resources": [],
               "prompts": [], "error": ""}
        client = None
        try:
            client = MCPClient(
                name, command_of(cfg), cwd=cfg.get("cwd"),
                env=cfg.get("env"), timeout=cfg.get("timeout") or timeout)
            client.start()
            clients.append(client)
            row["tools"] = [str(t.get("name") or "")
                            for t in (client.tools or []) if isinstance(t, dict)]
            try:
                row["resources"] = [str(r.get("uri") or r.get("name") or "")
                                    for r in client.list_resources()
                                    if isinstance(r, dict)]
            except Exception:
                pass
            try:
                row["prompts"] = [str(p.get("name") or "")
                                  for p in client.list_prompts()
                                  if isinstance(p, dict)]
            except Exception:
                pass
            row["ok"] = True
        except Exception as exc:  # noqa: BLE001
            row["error"] = "%s: %s" % (type(exc).__name__, str(exc)[:300])
        finally:
            rows.append(row)
    for c in clients:
        try:
            c.close()
        except Exception:
            pass
    return {"ok": True, "servers": rows, "count": len(rows)}


def build_external_tools(servers, timeout=20, sampling_fn=None, elicit_fn=None):
    """Start servers and return (external_tools, clients)."""
    external = {}
    clients = []
    try:
        for name, cfg in (servers or {}).items():
            cfg = dict(cfg or {})
            client = MCPClient(
                name, command_of(cfg), cwd=cfg.get("cwd"),
                env=cfg.get("env"), timeout=cfg.get("timeout") or timeout,
                sampling_fn=sampling_fn, elicit_fn=elicit_fn)
            tools = client.start()
            clients.append(client)
            for tool in tools:
                tname = str(tool.get("name") or "")
                if not tname:
                    continue
                full = "mcp__%s__%s" % (_safe(name), _safe(tname))
                schema = tool.get("inputSchema") or {
                    "type": "object", "properties": {}}
                external[full] = {
                    "spec": {"type": "function", "function": {
                        "name": full,
                        "description": str(tool.get("description") or
                                           ("MCP %s/%s" % (name, tname)))[:500],
                        "parameters": schema}},
                    "call": (lambda c=client, tn=tname: (lambda args: c.call_tool(tn, args)))(),
                }
            prefix = "mcp__%s__" % _safe(name)
            external[prefix + "resources_list"] = {
                "spec": {"type": "function", "function": {
                    "name": prefix + "resources_list",
                    "description": "MCP %s 资源列表" % name,
                    "parameters": {"type": "object", "properties": {}}}},
                "call": (lambda c=client: (lambda args: {
                    "ok": True,
                    "output": json.dumps(c.list_resources(), ensure_ascii=False)[:12000]}))(),
            }
            external[prefix + "resource_read"] = {
                "spec": {"type": "function", "function": {
                    "name": prefix + "resource_read",
                    "description": "MCP %s 读取资源" % name,
                    "parameters": {"type": "object", "properties": {
                        "uri": {"type": "string"}}, "required": ["uri"]}}},
                "call": (lambda c=client: (lambda args: c.read_resource(args.get("uri") or "")))(),
            }
            external[prefix + "prompts_list"] = {
                "spec": {"type": "function", "function": {
                    "name": prefix + "prompts_list",
                    "description": "MCP %s 提示词列表" % name,
                    "parameters": {"type": "object", "properties": {}}}},
                "call": (lambda c=client: (lambda args: {
                    "ok": True,
                    "output": json.dumps(c.list_prompts(), ensure_ascii=False)[:12000]}))(),
            }
            external[prefix + "prompt_get"] = {
                "spec": {"type": "function", "function": {
                    "name": prefix + "prompt_get",
                    "description": "MCP %s 获取提示词" % name,
                    "parameters": {"type": "object", "properties": {
                        "name": {"type": "string"},
                        "arguments": {"type": "object"}}, "required": ["name"]}}},
                "call": (lambda c=client: (lambda args: c.get_prompt(
                    args.get("name") or "", args.get("arguments") or {})))(),
            }
    except Exception:
        for c in clients:
            c.close()
        raise
    return external, clients
