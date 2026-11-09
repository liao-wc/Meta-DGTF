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

    def __init__(self, name, command, cwd=None, env=None, timeout=20):
        self.name = str(name or "mcp")
        self.command = [str(x) for x in (command or [])]
        self.cwd = str(cwd or ".")
        self.extra_env = dict(env or {})
        self.timeout = max(3, int(timeout or 20))
        self.proc = None
        self._id = 0
        self._lock = threading.Lock()
        self.tools = []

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
            if msg.get("id") == want_id:
                if msg.get("error"):
                    raise MCPError(str(msg["error"]))
                return msg.get("result") or {}
        raise MCPError("mcp timeout: " + self.name)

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
            errors="replace", bufsize=1)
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

    def call_tool(self, tool_name, arguments):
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
        return {"ok": not bool(result.get("isError")),
                "output": "\n".join(parts)[:12000],
                "raw": result}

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


def build_external_tools(servers, timeout=20):
    """Start servers and return (external_tools, clients)."""
    external = {}
    clients = []
    try:
        for name, cfg in (servers or {}).items():
            cfg = dict(cfg or {})
            client = MCPClient(
                name, cfg.get("command") or [], cwd=cfg.get("cwd"),
                env=cfg.get("env"), timeout=cfg.get("timeout") or timeout)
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
    except Exception:
        for c in clients:
            c.close()
        raise
    return external, clients
