# -*- coding: utf-8 -*-
"""Minimal MCP server that exercises elicitation/create."""
import json, sys

def send(obj):
    sys.stdout.write(json.dumps(obj, ensure_ascii=False) + "\n")
    sys.stdout.flush()

for line in sys.stdin:
    try:
        msg = json.loads(line)
    except Exception:
        continue
    mid = msg.get("id")
    method = msg.get("method")
    if method == "initialize":
        send({"jsonrpc": "2.0", "id": mid, "result": {
            "protocolVersion": "2024-11-05",
            "capabilities": {"elicitation": {}},
            "serverInfo": {"name": "elicit", "version": "0.1"}}})
    elif method == "notifications/initialized":
        continue
    elif method == "tools/list":
        send({"jsonrpc": "2.0", "id": mid, "result": {"tools": [{
            "name": "ask", "description": "Ask the client for a name.",
            "inputSchema": {"type": "object", "properties": {}}}]}})
    elif method == "tools/call":
        send({"jsonrpc": "2.0", "id": 9101, "method": "elicitation/create",
              "params": {"message": "请输入你的名字", "requestedSchema": {
                  "type": "object", "properties": {"name": {"type": "string"}},
                  "required": ["name"]}}})
        try:
            resp = json.loads(sys.stdin.readline())
            result = resp.get("result")
        except Exception as exc:
            result = {"error": repr(exc)}
        send({"jsonrpc": "2.0", "id": mid, "result": {
            "content": [{"type": "text", "text": "elicitation_result: " + json.dumps(result, ensure_ascii=False)}],
            "isError": False}})
    else:
        if mid is not None:
            send({"jsonrpc": "2.0", "id": mid, "result": {}})
