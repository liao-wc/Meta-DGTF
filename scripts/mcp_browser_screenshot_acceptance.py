# -*- coding: utf-8 -*-
"""Acceptance: MCP browser screenshot to PNG."""
from __future__ import annotations
import json, subprocess, sys
from pathlib import Path
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:  # noqa: BLE001
    pass
ROOT = Path(__file__).resolve().parent.parent
SHOT = ROOT / "tmp" / "mcp_browser_shot.png"
CALLS = [
    ["sa_browser_goto", {"url": "https://example.com"}],
    ["__sleep__", {"seconds": 1}],
    ["sa_browser_screenshot", {"path": str(SHOT)}],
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
        txt = ((call.get("result") or {}).get("content") or [{}])[0].get("text")
        return json.loads(txt or "{}")
    except Exception:
        return {}

rows = [inner(x) for x in (d.get("calls") or [])]
shot = rows[-1] if rows else {}
size = SHOT.stat().st_size if SHOT.is_file() else 0
out = {"ok": bool(d.get("ok")) and bool(shot.get("ok")) and size > 1000,
       "shot": {"ok": shot.get("ok"), "path": shot.get("path"),
                "reported_bytes": shot.get("bytes")},
       "file": str(SHOT), "file_bytes": size,
       "magic_png": SHOT.is_file() and SHOT.read_bytes()[:8] ==
                    b"\x89PNG\r\n\x1a\n"}
(ROOT / "docs" / "reports" /
 "mcp_browser_screenshot_acceptance_20261129.json").write_text(
    json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps(out, ensure_ascii=False, indent=1))
raise SystemExit(0 if out["ok"] else 1)
