# -*- coding: utf-8 -*-
"""DSH MCP manager 的 SA 适配：长期持有 MCP clients，支持 start/list/stop/reload。

与一次性 build_external_tools 不同，manager 保留进程与资源/提示清单，
供 App 或后续 Agent 复用；所有失败只影响对应 server。
"""
from __future__ import annotations

import threading
import time

from dgtf_engine.sa.mcp_client import MCPClient, command_of, load_mcp_servers


class MCPManager:
    def __init__(self):
        self._clients = {}
        self._lock = threading.RLock()
        self._started_at = 0.0

    def _row(self, name, client, error=""):
        row = {"name": name, "ok": not bool(error), "tools": [], "resources": [],
               "prompts": [], "error": error}
        if client is None:
            return row
        try:
            row["tools"] = [str(t.get("name") or "") for t in (client.tools or [])
                            if isinstance(t, dict)]
        except Exception:
            pass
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
        return row

    def start(self, servers, timeout=10) -> dict:
        rows = []
        with self._lock:
            for name, cfg in (servers or {}).items():
                name = str(name)
                if name in self._clients:
                    rows.append(self._row(name, self._clients[name]))
                    continue
                cfg = dict(cfg or {})
                try:
                    client = MCPClient(
                        name, command_of(cfg), cwd=cfg.get("cwd"),
                        env=cfg.get("env"),
                        timeout=cfg.get("timeout") or timeout)
                    client.start()
                    self._clients[name] = client
                    rows.append(self._row(name, client))
                except Exception as exc:  # noqa: BLE001
                    rows.append(self._row(
                        name, None,
                        "%s: %s" % (type(exc).__name__, str(exc)[:250])))
            self._started_at = time.time()
        return {"ok": all(r.get("ok") for r in rows) if rows else True,
                "servers": rows, "count": len(rows)}

    def list(self) -> dict:
        with self._lock:
            rows = [self._row(n, c) for n, c in self._clients.items()]
        return {"ok": True, "servers": rows, "count": len(rows),
                "started_at": self._started_at}

    def stop(self, name="") -> dict:
        with self._lock:
            names = [name] if name else list(self._clients.keys())
            stopped = []
            for n in names:
                client = self._clients.pop(str(n), None)
                if client is None:
                    continue
                try:
                    client.close()
                except Exception:
                    pass
                stopped.append(str(n))
        return {"ok": True, "stopped": stopped, "count": len(stopped)}

    def reload(self, servers, timeout=10) -> dict:
        self.stop()
        return self.start(servers, timeout=timeout)

    def close(self) -> None:
        self.stop()


_MANAGER = MCPManager()


def manager() -> MCPManager:
    return _MANAGER


def start_from_path(path, timeout=10) -> dict:
    return _MANAGER.start(load_mcp_servers(path), timeout=timeout)
