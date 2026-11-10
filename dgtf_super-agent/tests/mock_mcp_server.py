# -*- coding: utf-8 -*-
"""Tiny MCP stdio mock server for tests."""
import json
import sys

TOOLS = [{
    "name": "echo",
    "description": "echo text",
    "inputSchema": {"type": "object", "properties": {"text": {"type": "string"}},
                    "required": ["text"]},
}]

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
        res = {"protocolVersion": "2024-11-05", "capabilities": {"tools": {}},
               "serverInfo": {"name": "mock-mcp", "version": "0.1"}}
    elif method == "tools/list":
        res = {"tools": TOOLS}
    elif method == "resources/list":
        res = {"resources": [{"uri": "mock://hello", "name": "hello",
                              "mimeType": "text/plain"}]}
    elif method == "resources/read":
        uri = (msg.get("params") or {}).get("uri")
        res = {"contents": [{"uri": uri, "mimeType": "text/plain",
                             "text": "RESOURCE:" + str(uri)}]}
    elif method == "prompts/list":
        res = {"prompts": [{"name": "review", "description": "review prompt"}]}
    elif method == "prompts/get":
        res = {"messages": [{"role": "user", "content": {
            "type": "text", "text": "PROMPT:" + str((msg.get("params") or {}).get("name"))}}]}
    elif method == "tools/call":
        p = (msg.get("params") or {})
        if p.get("name") == "echo":
            text = str((p.get("arguments") or {}).get("text") or "")
            out = {"content": [{"type": "text", "text": "ECHO:" + text}], "isError": False}
        else:
            out = {"content": [{"type": "text", "text": "unknown tool"}], "isError": True}
        if rid is not None:
            print(json.dumps({"jsonrpc": "2.0", "id": rid, "result": out}), flush=True)
        continue
    else:
        if rid is None:
            continue
        print(json.dumps({"jsonrpc": "2.0", "id": rid,
                          "error": {"code": -32601, "message": "method not found"}}),
              flush=True)
        continue
    if rid is not None:
        print(json.dumps({"jsonrpc": "2.0", "id": rid, "result": res}), flush=True)
