# -*- coding: utf-8 -*-
"""Acceptance: MCP browser link page navigation + DOM click."""
from __future__ import annotations
import json, subprocess, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
CALLS = [
    ["sa_browser_goto", {"url": "https://httpbin.org/links/5/0"}],
    ["sa_browser_page", {}],
    ["sa_browser_page_click", {"node_id": "1"}],
    ["__sleep__", {"seconds": 2}],
    ["sa_browser_url", {}],
    ["sa_browser_page", {}],
]
cmd = [sys.executable, "-u", str(ROOT / "scripts" / "mcp_external_client.py"),
       str(ROOT / "configs" / "mcp_sa.json"), "--multi",
       json.dumps(CALLS, ensure_ascii=False)]
p = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True,
                   encoding="utf-8", errors="replace", timeout=240)
try:
    d = json.loads(p.stdout)
except Exception:
    d = {"ok": False, "raw": (p.stdout or "")[-1200:],
         "stderr": (p.stderr or "")[-600:]}

def inner(call):
    try:
        res = call.get("result")
        if isinstance(res, str):
            return json.loads(res or "{}")
        txt = ((res or {}).get("content") or [{}])[0].get("text")
        return json.loads(txt or "{}")
    except Exception:
        return {}

rows = [inner(x) for x in (d.get("calls") or [])]
goto = rows[0] if rows else {}
page1 = rows[1] if len(rows) > 1 else {}
click = rows[2] if len(rows) > 2 else {}
url = rows[3] if len(rows) > 3 else {}
page2 = rows[4] if len(rows) > 4 else {}
snap1 = str((page1.get("result") or {}).get("snapshot") or "")
snap2 = str((page2.get("result") or {}).get("snapshot") or "")
cur = str((url.get("result") or {}).get("url") or "")
out = {"ok": bool(d.get("ok")) and bool(goto.get("ok"))
       and bool(page1.get("ok")) and "node_id=1" in snap1
       and bool(click.get("ok")) and cur.endswith("/links/5/1")
       and bool(page2.get("ok")),
       "goto": {"ok": goto.get("ok"), "focused": goto.get("focused"),
                "url": ((goto.get("result") or {}).get("url"))},
       "links_loaded": "node_id=1" in snap1,
       "click_ok": click.get("ok"),
       "final_url": cur,
       "click_navigated": cur.endswith("/links/5/1"),
       "page_after_ok": page2.get("ok")}
(ROOT / "docs" / "reports" /
 "mcp_browser_nav_acceptance_20261129.json").write_text(
    json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps(out, ensure_ascii=False, indent=1))
raise SystemExit(0 if out["ok"] else 1)
