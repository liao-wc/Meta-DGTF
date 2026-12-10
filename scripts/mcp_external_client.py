# -*- coding: utf-8 -*-
"""Standalone external MCP client (no SA imports).

Usage: python scripts/mcp_external_client.py <config.json> [tool] [jsonArgs]
"""
from __future__ import annotations
import json
import subprocess
import sys
import time
from pathlib import Path


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    cfg_path = Path(sys.argv[1] if len(sys.argv) > 1 else "configs/mcp_desktop.json")
    tool = sys.argv[2] if len(sys.argv) > 2 else "desktop_windows"
    args = json.loads(sys.argv[3] if len(sys.argv) > 3 else "{}")
    multi = None
    if tool == "--multi":
        multi = json.loads(sys.argv[3] if len(sys.argv) > 3 else "[]")
        tool = str((multi[0] or [""])[0]) if multi else ""
        args = dict((multi[0] or ["", {}])[1]) if multi else {}
    servers = json.loads(cfg_path.read_text(encoding="utf-8"))["servers"]
    cfg = servers.get("sa-desktop") or next(iter(servers.values()))
    cmd = [cfg["command"], *(cfg.get("args") or [])]
    p = subprocess.Popen(cmd, cwd=cfg.get("cwd") or ".",
                         stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                         stderr=subprocess.DEVNULL, text=True,
                         encoding="utf-8", errors="replace", bufsize=1,
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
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
        calls = multi if multi else [[tool, args]]
        results = []
        for name, cargs in calls:
            if str(name) == "__sleep__":
                time.sleep(float((cargs or {}).get("seconds") or 1))
                continue
            called = rpc("tools/call", {"name": str(name),
                                        "arguments": dict(cargs or {})})
            results.append({"tool": str(name),
                            "result": called.get("result")})
        out = {"ok": bool(init.get("result")) and bool(names),
               "protocol": (init.get("result") or {}).get("protocolVersion"),
               "server": (init.get("result") or {}).get("serverInfo"),
               "tools": names}
        if multi is not None:
            out["calls"] = results
            out["ok"] = bool(out["ok"]) and all(
                "isError" not in (r.get("result") or {})
                or not (r.get("result") or {}).get("isError")
                for r in results)
        else:
            out["call"] = results[0]["result"]
        print(json.dumps(out, ensure_ascii=False, indent=1))
        return 0
    finally:
        try:
            p.kill()
        except Exception:
            pass


if __name__ == "__main__":
    raise SystemExit(main())
