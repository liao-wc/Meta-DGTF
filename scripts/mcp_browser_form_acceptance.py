# -*- coding: utf-8 -*-
"""Acceptance: MCP browser form fill + submit in one session."""
from __future__ import annotations
import json, subprocess, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
CALLS = [
    ["sa_browser_goto", {"url": "https://httpbin.org/forms/post"}],
    ["sa_browser_page", {}],
    ["sa_browser_page_click", {"node_id": "1"}],
    ["sa_browser_page_type", {"text": "SA_MCP"}],
    ["sa_browser_page", {}],
    ["sa_browser_page_click", {"node_id": "13"}],
    ["__sleep__", {"seconds": 3}],
    ["sa_browser_url", {}],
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
click1 = rows[2] if len(rows) > 2 else {}
typed = rows[3] if len(rows) > 3 else {}
page2 = rows[4] if len(rows) > 4 else {}
sub = rows[5] if len(rows) > 5 else {}
url = rows[6] if len(rows) > 6 else {}
snap2 = str((page2.get("result") or {}).get("snapshot") or "")
snap1 = str((page1.get("result") or {}).get("snapshot") or "")
cur_url = str((url.get("result") or {}).get("url") or "")
out = {
    "ok": bool(d.get("ok")) and bool(goto.get("ok")) and bool(page1.get("ok"))
          and bool(click1.get("ok")) and bool(typed.get("ok"))
          and bool(page2.get("ok")) and bool(sub.get("ok"))
          and "SA_MCP" in snap2
          and cur_url.rstrip("/").endswith("httpbin.org/post"),
    "goto": {"ok": goto.get("ok"), "focused": goto.get("focused")},
    "page1_ok": page1.get("ok"),
    "input_visible": "custname" in snap1,
    "click_input": click1.get("ok"),
    "typed": typed.get("ok"),
    "value_set": 'value="SA_MCP"' in snap2,
    "click_submit": sub.get("ok"),
    "final_url": cur_url,
    "submit_navigated": cur_url.rstrip("/").endswith("httpbin.org/post"),
}
(ROOT / "docs" / "reports" /
 "mcp_browser_form_acceptance_20261129.json").write_text(
    json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps(out, ensure_ascii=False, indent=1))
raise SystemExit(0 if out["ok"] else 1)
