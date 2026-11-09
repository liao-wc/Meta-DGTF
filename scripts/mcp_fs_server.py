# -*- coding: utf-8 -*-
"""Read-only MCP filesystem server for Super Agent (stdio JSON-RPC)."""
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

TOOLS = [
    {"name": "list_files", "description": "List files under the project root",
     "inputSchema": {"type": "object", "properties": {
         "path": {"type": "string"}, "limit": {"type": "integer"}}}},
    {"name": "read_file", "description": "Read a UTF-8 text file under the project root",
     "inputSchema": {"type": "object", "properties": {
         "path": {"type": "string"}, "max_chars": {"type": "integer"}},
         "required": ["path"]}},
]


def safe(rel):
    p = (ROOT / str(rel or ".")).resolve()
    if not str(p).startswith(str(ROOT.resolve())):
        return None
    return p


def call(name, args):
    args = args or {}
    if name == "list_files":
        base = safe(args.get("path") or ".")
        if base is None or not base.is_dir():
            return {"content": [{"type": "text", "text": "not_allowed"}], "isError": True}
        limit = max(1, min(500, int(args.get("limit") or 100)))
        rows = []
        for p in sorted(base.rglob("*")):
            rel = str(p.relative_to(ROOT)).replace("\\", "/")
            if any(x in rel.split("/") for x in (".git", ".env")):
                continue
            if any(x in rel.lower() for x in ("access_token", "id_rsa", "agent_keys")):
                continue
            if p.is_file():
                rows.append(rel)
            if len(rows) >= limit:
                break
        return {"content": [{"type": "text", "text": "\n".join(rows)}], "isError": False}
    if name == "read_file":
        p = safe(args.get("path") or "")
        rel = str(p.relative_to(ROOT)).replace("\\", "/") if p else ""
        if (p is None or not p.is_file() or p.name == ".env"
                or ".git" in rel.split("/")
                or any(x in rel.lower() for x in ("access_token", "id_rsa", "agent_keys"))):
            return {"content": [{"type": "text", "text": "not_allowed"}], "isError": True}
        n = max(200, min(20000, int(args.get("max_chars") or 8000)))
        return {"content": [{"type": "text",
                             "text": p.read_text(encoding="utf-8", errors="replace")[:n]}],
                "isError": False}
    return {"content": [{"type": "text", "text": "unknown_tool"}], "isError": True}


for line in sys.stdin:
    line = line.strip()
    if not line:
        continue
    try:
        msg = json.loads(line)
    except Exception:
        continue
    rid = msg.get("id")
    method = msg.get("method")
    if method == "initialize":
        result = {"protocolVersion": "2024-11-05", "capabilities": {"tools": {}},
                  "serverInfo": {"name": "dgtf-fs", "version": "0.1"}}
    elif method == "tools/list":
        result = {"tools": TOOLS}
    elif method == "tools/call":
        params = msg.get("params") or {}
        result = call(params.get("name"), params.get("arguments") or {})
    else:
        if rid is not None:
            print(json.dumps({"jsonrpc": "2.0", "id": rid,
                              "error": {"code": -32601, "message": "method not found"}}),
                  flush=True)
        continue
    if rid is not None:
        print(json.dumps({"jsonrpc": "2.0", "id": rid, "result": result},
                         ensure_ascii=False), flush=True)
