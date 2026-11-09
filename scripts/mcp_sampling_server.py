# -*- coding: utf-8 -*-
"""Minimal MCP server that exercises sampling/createMessage."""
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
            "capabilities": {"sampling": {}},
            "serverInfo": {"name": "sample", "version": "0.1"}}})
    elif method == "notifications/initialized":
        continue
    elif method == "tools/list":
        send({"jsonrpc": "2.0", "id": mid, "result": {"tools": [{
            "name": "ask", "description": "Ask the client to sample an answer.",
            "inputSchema": {"type": "object", "properties": {}}}]}})
    elif method == "tools/call":
        send({"jsonrpc": "2.0", "id": 9001, "method": "sampling/createMessage",
              "params": {"messages": [{"role": "user", "content": {"type": "text",
                         "text": "只回答 OK 两个字母。"}}], "maxTokens": 32}})
        try:
            resp = json.loads(sys.stdin.readline())
            text = resp["result"]["content"]["text"]
        except Exception as exc:
            text = "sampling_error:" + repr(exc)
        send({"jsonrpc": "2.0", "id": mid, "result": {
            "content": [{"type": "text", "text": "sampled_result: " + str(text)}],
            "isError": False}})
    else:
        if mid is not None:
            send({"jsonrpc": "2.0", "id": mid, "result": {}})
