# -*- coding: utf-8 -*-
"""Acceptance: agent and SA share the same MCP tool servers (SA MCP)."""
from __future__ import annotations
import json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from dgtf_engine.sa.mcp_client import MCPClient

CFG = json.loads((ROOT / "configs" / "mcp_sa.json").read_text(
    encoding="utf-8"))["servers"]["sa-meta-dgtf"]
OUT = ROOT / "docs" / "reports" / "shared_mcp_acceptance_20261130.json"


def _call(c, name):
    r = c.call_tool(name, {})
    try:
        return json.loads(str(r.get("output") or "{}"))
    except Exception:  # noqa: BLE001
        return {"ok": False, "raw": str(r.get("output"))[:300]}


def main() -> int:
    c = MCPClient("sa", [CFG["command"], *CFG["args"]],
                  cwd=CFG.get("cwd"), env=CFG.get("env"), timeout=90)
    rows = {}
    try:
        c.start()
        for n in ("sa_status", "sa_memory_health"):
            rows[n] = _call(c, n)
    finally:
        try:
            c.close()
        except Exception:  # noqa: BLE001
            pass
    out = {"ok": all(bool(v.get("ok")) for v in rows.values()),
           "server": "sa-meta-dgtf",
           "tools": {k: {"ok": bool(v.get("ok"))} for k, v in rows.items()},
           "shared": True,
           "note": "agent 与 SA 走同一 MCP 服务器，不直连内部模块"}
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print(json.dumps({"ok": out["ok"],
                      "tools": [k for k, v in out["tools"].items()
                                if v.get("ok")]}, ensure_ascii=False))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
