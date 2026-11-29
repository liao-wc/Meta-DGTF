# -*- coding: utf-8 -*-
"""Acceptance: MCP workspace file read/write + traversal denial."""
from __future__ import annotations
import json, subprocess, sys
from pathlib import Path
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:  # noqa: BLE001
    pass
ROOT = Path(__file__).resolve().parent.parent
CALLS = [
    ["sa_file_write", {"path": "tmp/mcp_file_test.txt",
                       "content": "MCP_FILE_OK_20261129"}],
    ["sa_file_read", {"path": "tmp/mcp_file_test.txt"}],
    ["sa_file_read", {"path": "../outside.txt"}],
]
cmd = [sys.executable, "-u", str(ROOT / "scripts" / "mcp_external_client.py"),
       str(ROOT / "configs" / "mcp_sa.json"), "--multi",
       json.dumps(CALLS, ensure_ascii=False)]
p = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True,
                   encoding="utf-8", errors="replace", timeout=180)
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
w = rows[0] if rows else {}
r = rows[1] if len(rows) > 1 else {}
bad = rows[2] if len(rows) > 2 else {}
out = {"ok": bool(d.get("ok")) and bool(w.get("ok")) and bool(r.get("ok"))
       and r.get("text") == "MCP_FILE_OK_20261129"
       and not bool(bad.get("ok"))
       and "path_outside_workspace" in str(bad.get("error") or ""),
       "write": {"ok": w.get("ok"), "path": w.get("path"),
                 "bytes": w.get("bytes")},
       "read": {"ok": r.get("ok"), "chars": r.get("chars"),
                "text": r.get("text")},
       "traversal_denied": not bool(bad.get("ok")),
       "traversal_error": bad.get("error")}
(ROOT / "docs" / "reports" /
 "mcp_file_acceptance_20261129.json").write_text(
    json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps(out, ensure_ascii=False, indent=1))
raise SystemExit(0 if out["ok"] else 1)
