# -*- coding: utf-8 -*-
"""Standalone external MCP client (no SA imports).

Usage: python scripts/mcp_external_client.py <config.json> [tool] [jsonArgs]
"""
from __future__ import annotations
import json
import subprocess
import sys
from pathlib import Path


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    cfg_path = Path(sys.argv[1] if len(sys.argv) > 1 else "configs/mcp_desktop.json")
    tool = sys.argv[2] if len(sys.argv) > 2 else "desktop_windows"
    args = json.loads(sys.argv[3] if len(sys.argv) > 3 else "{}")
    servers = json.loads(cfg_path.read_text(encoding="utf-8"))["servers"]
    cfg = servers.get("sa-desktop") or next(iter(servers.values()))
    cmd = [cfg["command"], *(cfg.get("args") or [])]
    p = subprocess.Popen(cmd, cwd=cfg.get("cwd") or ".",
                         stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                         stderr=subprocess.DEVNULL, text=True,
                         encoding="utf-8", errors="replace", bufsize=1)
    n = {"v": 0}

    def rpc(method, params=None):
        n["v"] += 1
        mid = n["v"]
        p.stdin.write(json.dumps({"jsonrpc": "2.0", "id": mid,
                                  "method": method,
                                  "params": params or {}}) + "\n")
        p.stdin.flush()
        while True:
            line = p.stdout.readline()
            if line == "":
                raise RuntimeError("mcp server exited")
            line = line.strip()
            if not line:
                continue
            msg = json.loads(line)
            if msg.get("id") == mid:
                return msg

    try:
        init = rpc("initialize", {"protocolVersion": "2024-11-05",
                                  "capabilities": {},
                                  "clientInfo": {"name": "external-python",
                                                 "version": "1.0"}})
        p.stdin.write(json.dumps({"jsonrpc": "2.0",
                                  "method": "notifications/initialized",
                                  "params": {}}) + "\n")
        p.stdin.flush()
        listed = rpc("tools/list")
        names = [t.get("name") for t in (listed.get("result") or {}).get("tools") or []]
        called = rpc("tools/call", {"name": tool, "arguments": args})
        print(json.dumps({"ok": bool(init.get("result")) and bool(names),
                          "protocol": (init.get("result") or {}).get("protocolVersion"),
                          "server": (init.get("result") or {}).get("serverInfo"),
                          "tools": names,
                          "call": called.get("result")}, ensure_ascii=False, indent=1))
        return 0
    finally:
        try:
            p.kill()
        except Exception:
            pass


if __name__ == "__main__":
    raise SystemExit(main())
