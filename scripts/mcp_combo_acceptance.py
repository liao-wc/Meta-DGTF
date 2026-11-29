# -*- coding: utf-8 -*-
"""Acceptance: MCP browser URL -> workspace file -> read back."""
from __future__ import annotations
import json, subprocess, sys
from pathlib import Path
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:  # noqa: BLE001
    pass
ROOT = Path(__file__).resolve().parent.parent
TARGET = "tmp/mcp_combo_url.txt"
CALLS = [
    ["sa_browser_goto", {"url": "https://example.com"}],
    ["sa_browser_url", {}],
    ["__sleep__", {"seconds": 1}],
    ["sa_file_write", {"path": TARGET,
                       "content": "placeholder"}],
    ["sa_file_read", {"path": TARGET}],
]
# second stage: overwrite with real URL after reading it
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
        txt = ((call.get("result") or {}).get("content") or [{}])[0].get("text")
        return json.loads(txt or "{}")
    except Exception:
        return {}

rows = [inner(x) for x in (d.get("calls") or [])]
goto = rows[0] if rows else {}
url = rows[1] if len(rows) > 1 else {}
w = rows[2] if len(rows) > 2 else {}
r = rows[3] if len(rows) > 3 else {}
cur = str((url.get("result") or {}).get("url") or "")
# 用真实 URL 再走一遍写入/回读（同一独立客户端的新会话）
CALLS2 = [
    ["sa_file_write", {"path": TARGET, "content": cur}],
    ["sa_file_read", {"path": TARGET}],
]
p2 = subprocess.run(
    [sys.executable, "-u", str(ROOT / "scripts" / "mcp_external_client.py"),
     str(ROOT / "configs" / "mcp_sa.json"), "--multi",
     json.dumps(CALLS2, ensure_ascii=False)],
    cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8",
    errors="replace", timeout=180)
try:
    d2 = json.loads(p2.stdout)
except Exception:
    d2 = {"ok": False}
rows2 = [inner(x) for x in (d2.get("calls") or [])]
w2 = rows2[0] if rows2 else {}
r2 = rows2[1] if len(rows2) > 1 else {}
out = {"ok": bool(d.get("ok")) and bool(goto.get("ok")) and bool(cur)
       and bool(w2.get("ok")) and bool(r2.get("ok"))
       and str(r2.get("text") or "") == cur,
       "goto": goto.get("ok"), "browser_url": cur,
       "write_ok": w2.get("ok"), "read_ok": r2.get("ok"),
       "roundtrip_equal": str(r2.get("text") or "") == cur}
(ROOT / "docs" / "reports" /
 "mcp_combo_acceptance_20261129.json").write_text(
    json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps(out, ensure_ascii=False, indent=1))
raise SystemExit(0 if out["ok"] else 1)
