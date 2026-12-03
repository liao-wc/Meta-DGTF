# -*- coding: utf-8 -*-
"""Acceptance: desktop_parallel read-only fan-out + cross check."""
from __future__ import annotations
import json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from dgtf_engine.sa.mcp_client import MCPClient

CFG = json.loads((ROOT / "configs" / "mcp_desktop.json").read_text(
    encoding="utf-8"))["servers"]["sa-desktop"]
OUT = ROOT / "docs" / "reports" / "desktop_parallel_acceptance_20261129.json"


def _parse(res):
    try:
        return json.loads(str((res or {}).get("output") or "{}"))
    except Exception:
        return {}


def main() -> int:
    c = MCPClient("desktop", [CFG["command"], *CFG["args"]],
                  cwd=CFG.get("cwd"), env=CFG.get("env"), timeout=120)
    d = {}
    try:
        c.start()
        d = _parse(c.call_tool("desktop_parallel", {
            "tasks": [{"tool": "desktop_context", "args": {}},
                      {"tool": "desktop_windows", "args": {}},
                      {"tool": "desktop_process",
                       "args": {"action": "list"}}]}))
    finally:
        try:
            c.close()
        except Exception:  # noqa: BLE001
            pass
    cross = d.get("cross_check") or {}
    out = {"ok": bool(d.get("ok")) and int(d.get("count") or 0) == 3
           and bool(cross.get("window_count"))
           and int(cross.get("process_count") or 0) > 0,
           "count": d.get("count"),
           "cross_check": cross,
           "tools": [{"tool": x.get("tool"), "ok": x.get("ok")}
                     for x in (d.get("results") or [])]}
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print(json.dumps({"ok": out["ok"], "count": out["count"],
                      "window_count": cross.get("window_count"),
                      "process_count": cross.get("process_count")},
                     ensure_ascii=False))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
