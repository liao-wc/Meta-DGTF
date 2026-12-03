# -*- coding: utf-8 -*-
"""Acceptance: browser goto + page, then close only the tab we opened."""
from __future__ import annotations
import json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from dgtf_engine.sa.mcp_client import MCPClient

CFG = json.loads((ROOT / "configs" / "mcp_sa.json").read_text(
    encoding="utf-8"))["servers"]["sa-meta-dgtf"]
OUT = ROOT / "docs" / "reports" / "mcp_browser_acceptance_20261129.json"


def _parse(res):
    try:
        if isinstance(res, dict) and res.get("output"):
            return json.loads(str(res.get("output") or "{}"))
        txt = ((res or {}).get("content") or [{}])[0].get("text")
        return json.loads(txt or "{}")
    except Exception:
        return {}


def main() -> int:
    c = MCPClient("sa", [CFG["command"], *CFG["args"]],
                  cwd=CFG.get("cwd"), env=CFG.get("env"), timeout=180)
    goto, page, closed = {}, {}, None
    tab_id = None
    try:
        c.start()
        goto = _parse(c.call_tool("sa_browser_goto",
                                  {"url": "https://example.com"}))
        page = _parse(c.call_tool("sa_browser_page", {}))
        tab = goto.get("result") if isinstance(goto.get("result"), dict) else {}
        tab_id = tab.get("tab_id")
        if goto.get("opened_by") == "tabs_new" and tab_id:
            closed = bool(_parse(c.call_tool(
                "sa_browser_close_tab", {"tab_id": int(tab_id)})).get("ok"))
    finally:
        try:
            c.close()
        except Exception:  # noqa: BLE001
            pass
    tab = goto.get("result") if isinstance(goto.get("result"), dict) else {}
    out = {"ok": bool(goto.get("ok")) and bool(page.get("ok"))
           and str(tab.get("title") or "").lower().startswith("example")
           and closed is not False,
           "protocol": None,
           "tools": 0,
           "goto": {"ok": goto.get("ok"),
                    "opened_by": goto.get("opened_by"),
                    "tab_id": tab_id, "title": tab.get("title"),
                    "url": tab.get("url")},
           "closed_own_tab": closed,
           "page": {"ok": page.get("ok"), "tool": page.get("tool")}}
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=1))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
