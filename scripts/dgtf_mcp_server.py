# -*- coding: utf-8 -*-
"""DGTF MCP Server (stdio, JSON-RPC 2.0).

供 @deepseek-ai/dsh-mcp-client 接入；注册 dgtf_verify / dgtf_engine /
dgtf_memory_recall / dgtf_memory_remember 四个模型可调用工具。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "dgtf_app"))

PROTOCOL = "2024-11-05"
TOOLS = [
    {
        "name": "dgtf_verify",
        "description": "DGTF answer gates verification for a task/answer pair.",
        "inputSchema": {"type": "object",
                        "properties": {"task": {"type": "string"},
                                       "answer": {"type": "string"}},
                        "required": ["task", "answer"]},
    },
    {
        "name": "dgtf_engine",
        "description": "Run the full DGTF engine bridge and return its report.",
        "inputSchema": {"type": "object",
                        "properties": {"task": {"type": "string"},
                                       "answer": {"type": "string"}},
                        "required": ["task", "answer"]},
    },
    {
        "name": "dgtf_memory_recall",
        "description": "Recall long-term memory by query.",
        "inputSchema": {"type": "object",
                        "properties": {"query": {"type": "string"},
                                       "limit": {"type": "integer"}},
                        "required": ["query"]},
    },
    {
        "name": "dgtf_memory_remember",
        "description": "Write a task/answer pair into long-term memory.",
        "inputSchema": {"type": "object",
                        "properties": {"task": {"type": "string"},
                                       "answer": {"type": "string"},
                                       "quality": {"type": "number"}},
                        "required": ["task", "answer"]},
    },
]


def _tool_result(text, is_error=False):
    return {"content": [{"type": "text", "text": str(text)[:12000]}],
            "isError": bool(is_error)}


def _call_tool(name, args):
    args = args or {}
    if name in ("dgtf_verify", "dgtf_engine"):
        task = str(args.get("task") or "").strip()
        answer = str(args.get("answer") or "").strip()
        if not task:
            return _tool_result("task_required", True)
        from dgtf_engine.sa.arch import kernel as _kern
        _pack = _kern.pack(task, answer)
        _audit = _kern.audit_pack(_pack)
        gates = {"block": (not answer.strip()) or _audit.get("status") == "fail",
                 "status": _audit.get("status"),
                 "reports": _audit.get("reports") or {}}
        mods = {"kernel": {"pack": _pack.get("schema"),
                           "audit": _audit.get("status")}}
        report = {"ok": True, "modules": mods, "repairs": [],
                  "warnings": []}
        return _tool_result(json.dumps({
            "ok": True, "tool": name, "task": task[:500],
            "answer_chars": len(answer), "answer_gates": gates,
            "blocked": bool(gates.get("block")),
            "module_keys": sorted(mods.keys()),
            "report": report if name == "dgtf_engine" else None,
        }, ensure_ascii=False))
    if name == "dgtf_memory_recall":
        from dgtf_super_agent.src.global_memory import GlobalMemory
        q = str(args.get("query") or "").strip()
        n = int(args.get("limit") or 3)
        rows = GlobalMemory(ROOT).recall(q, limit=n)
        return _tool_result(json.dumps({"ok": True, "query": q, "rows": rows},
                                       ensure_ascii=False))
    if name == "dgtf_memory_remember":
        from dgtf_super_agent.src.global_memory import GlobalMemory
        task = str(args.get("task") or "").strip()
        answer = str(args.get("answer") or "").strip()
        if not task or not answer:
            return _tool_result("task_and_answer_required", True)
        changed = bool(GlobalMemory(ROOT).remember(
            task, answer, channel="content", self_note="dgtf-mcp",
            quality=float(args.get("quality") or 60), route="dsh-mcp"))
        return _tool_result(json.dumps({"ok": True, "remembered": changed},
                                       ensure_ascii=False))
    return _tool_result("unknown_tool: %s" % name, True)


def _handle(req):
    method = str(req.get("method") or "")
    rid = req.get("id")
    if method == "initialize":
        return {"jsonrpc": "2.0", "id": rid, "result": {
            "protocolVersion": PROTOCOL,
            "capabilities": {"tools": {}},
            "serverInfo": {"name": "dgtf-mcp", "version": "1.0.0"}}}
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": rid, "result": {"tools": TOOLS}}
    if method == "tools/call":
        params = req.get("params") or {}
        try:
            out = _call_tool(str(params.get("name") or ""),
                             params.get("arguments") or {})
        except Exception as exc:  # noqa: BLE001
            out = _tool_result("%s: %s" % (type(exc).__name__, str(exc)[:500]),
                               True)
        return {"jsonrpc": "2.0", "id": rid, "result": out}
    if method in ("notifications/initialized", "initialized"):
        return None
    if method == "ping":
        return {"jsonrpc": "2.0", "id": rid, "result": {}}
    return {"jsonrpc": "2.0", "id": rid,
            "error": {"code": -32601, "message": "method_not_found"}}


def main():
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except Exception:
            continue
        if not isinstance(req, dict):
            continue
        try:
            resp = _handle(req)
        except Exception as exc:  # noqa: BLE001
            resp = {"jsonrpc": "2.0", "id": req.get("id"),
                    "error": {"code": -32603,
                              "message": "%s: %s" % (
                                  type(exc).__name__, str(exc)[:300])}}
        if resp is not None:
            sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
            sys.stdout.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
