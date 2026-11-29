# -*- coding: utf-8 -*-
"""Acceptance: MCP browser multi-tab create/list/close."""
from __future__ import annotations
import json, subprocess, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
CALLS = [
    ["sa_browser_goto", {"url": "https://example.com"}],
    ["sa_browser_new_tab", {"url": "https://httpbin.org/html"}],
    ["sa_browser_tabs", {}],
    ["sa_browser_new_tab", {"url": "https://httpbin.org/links/5/0"}],
    ["sa_browser_tabs", {}],
    ["sa_browser_close_tab", {"tab_id": 3}],
    ["sa_browser_tabs", {}],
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
def _tabs(i):
    return (rows[i].get("result") or []) if len(rows) > i else []
create1 = rows[1] if len(rows) > 1 else {}
create2 = rows[3] if len(rows) > 3 else {}
t1, t2, t3 = _tabs(2), _tabs(4), _tabs(6)
out = {"ok": bool(d.get("ok")) and bool(create1.get("ok"))
       and bool(create2.get("ok")) and len(t1) >= 2 and len(t2) >= 3
       and len(t3) == 2,
       "tab1": {"ok": create1.get("ok"),
                "tab_id": (create1.get("result") or {}).get("tab_id")},
       "tab2": {"ok": create2.get("ok"),
                "tab_id": (create2.get("result") or {}).get("tab_id")},
       "tabs_after_first": len(t1), "tabs_after_second": len(t2),
       "tabs_after_close": len(t3),
       "titles": [str(x.get("title")) for x in t2][:5]}
(ROOT / "docs" / "reports" /
 "mcp_browser_tabs_acceptance_20261129.json").write_text(
    json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps(out, ensure_ascii=False, indent=1))
raise SystemExit(0 if out["ok"] else 1)
