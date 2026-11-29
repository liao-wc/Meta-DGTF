# -*- coding: utf-8 -*-
"""Acceptance: MCP browser goto + page in one external session."""
from __future__ import annotations
import json, subprocess, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
CMD = [sys.executable, "-u", str(ROOT / "scripts" / "mcp_external_client.py"),
       str(ROOT / "configs" / "mcp_sa.json"), "--multi",
       json.dumps([["sa_browser_goto", {"url": "https://example.com"}],
                   ["sa_browser_page", {}]])]
p = subprocess.run(CMD, cwd=str(ROOT), capture_output=True, text=True,
                   encoding="utf-8", errors="replace", timeout=180)
try:
    d = json.loads(p.stdout)
except Exception:
    d = {"ok": False, "raw": (p.stdout or "")[-1000:],
         "stderr": (p.stderr or "")[-500:]}
calls = d.get("calls") or []
def _inner(call):
    try:
        txt = ((call.get("result") or {}).get("content") or [{}])[0].get("text")
        return json.loads(txt or "{}")
    except Exception:
        return {}
goto = _inner(calls[0]) if calls else {}
page = _inner(calls[1]) if len(calls) > 1 else {}
tab = (goto.get("result") or {}) if isinstance(goto.get("result"), dict) else {}
out = {"ok": bool(d.get("ok")) and bool(goto.get("ok"))
       and bool(page.get("ok"))
       and str(tab.get("title") or "").lower().startswith("example"),
       "protocol": d.get("protocol"),
       "tools": len(d.get("tools") or []),
       "goto": {"ok": goto.get("ok"), "opened_by": goto.get("opened_by"),
                "tab_id": tab.get("tab_id"), "title": tab.get("title"),
                "url": tab.get("url")},
       "page": {"ok": page.get("ok"), "tool": page.get("tool")}}
(ROOT / "docs" / "reports" /
 "mcp_browser_acceptance_20261129.json").write_text(
    json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps(out, ensure_ascii=False, indent=1))
raise SystemExit(0 if out["ok"] else 1)
