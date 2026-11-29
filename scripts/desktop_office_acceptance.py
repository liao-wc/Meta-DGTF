# -*- coding: utf-8 -*-
"""Acceptance: Office COM direct control (Excel/Word) through desktop MCP."""
from __future__ import annotations
import json, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
XLSX = (ROOT / "tmp" / "r68_office_accept.xlsx").resolve()
DOCX = (ROOT / "tmp" / "r68_office_accept.docx").resolve()
for p in (XLSX, DOCX):
    try:
        p.unlink()
    except Exception:
        pass
CALLS = [
    ["desktop_office", {"app": "excel", "action": "write", "path": str(XLSX),
                        "cell": "A1", "text": "R68_EXCEL_ACCEPT"}],
    ["desktop_office", {"app": "excel", "action": "read", "path": str(XLSX),
                        "cell": "A1"}],
    ["desktop_office", {"app": "word", "action": "write", "path": str(DOCX),
                        "text": "R68_WORD_ACCEPT"}],
    ["desktop_office", {"app": "word", "action": "read", "path": str(DOCX)}],
]
cmd = [sys.executable, "-u", str(ROOT / "scripts" / "mcp_external_client.py"),
       str(ROOT / "configs" / "mcp_desktop.json"), "--multi",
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
xw = rows[0] if len(rows) > 0 else {}
xr = rows[1] if len(rows) > 1 else {}
ww = rows[2] if len(rows) > 2 else {}
wr = rows[3] if len(rows) > 3 else {}
out = {"ok": bool(d.get("ok"))
       and bool(xw.get("ok")) and xw.get("read_back") == "R68_EXCEL_ACCEPT"
       and bool(xr.get("ok")) and xr.get("value") == "R68_EXCEL_ACCEPT"
       and bool(ww.get("ok")) and "R68_WORD_ACCEPT" in str(ww.get("read_back") or "")
       and bool(wr.get("ok")) and "R68_WORD_ACCEPT" in str(wr.get("value") or "")
       and XLSX.is_file() and DOCX.is_file(),
       "excel_write": xw.get("read_back"), "excel_read": xr.get("value"),
       "word_write": str(ww.get("read_back") or "")[:80],
       "word_read": str(wr.get("value") or "")[:80],
       "xlsx_bytes": XLSX.stat().st_size if XLSX.is_file() else 0,
       "docx_bytes": DOCX.stat().st_size if DOCX.is_file() else 0}
(ROOT / "docs" / "reports" / "desktop_office_acceptance_20261129.json").write_text(
    json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps({k: out[k] for k in ("ok", "excel_read", "word_read",
                                     "xlsx_bytes", "docx_bytes")},
                 ensure_ascii=False))
raise SystemExit(0 if out["ok"] else 1)
