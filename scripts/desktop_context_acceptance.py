# -*- coding: utf-8 -*-
"""Acceptance: desktop situational awareness (foreground/process/windows)."""
from __future__ import annotations
import json, subprocess, sys
from pathlib import Path
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:  # noqa: BLE001
    pass
ROOT = Path(__file__).resolve().parent.parent
CALLS = [["desktop_context", {}]]
cmd = [sys.executable, "-u", str(ROOT / "scripts" / "mcp_external_client.py"),
       str(ROOT / "configs" / "mcp_desktop.json"), "--multi",
       json.dumps(CALLS, ensure_ascii=False)]
p = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True,
                   encoding="utf-8", errors="replace", timeout=120)
try:
    d = json.loads(p.stdout)
except Exception:
    d = {"ok": False, "raw": (p.stdout or "")[-1000:]}

def inner(call):
    try:
        res = call.get("result")
        if isinstance(res, str):
            return json.loads(res or "{}")
        txt = ((res or {}).get("content") or [{}])[0].get("text")
        return json.loads(txt or "{}")
    except Exception:
        return {}

ctx = inner((d.get("calls") or [{}])[0]) if d.get("calls") else {}
fg = ctx.get("foreground") or {}
out = {"ok": bool(d.get("ok")) and bool(ctx.get("ok"))
       and len(ctx.get("windows") or []) > 0
       and "cursor" in ctx and "autonomy" in ctx,
       "foreground": {"title": fg.get("title"), "pid": fg.get("pid"),
                      "process": fg.get("process")},
       "windows_n": len(ctx.get("windows") or []),
       "has_clipboard": "clipboard_head" in ctx,
       "has_autonomy": "autonomy" in ctx}
(ROOT / "docs" / "reports" / "desktop_context_acceptance_20261129.json").write_text(
    json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps({"ok": out["ok"],
                  "foreground": out["foreground"]["title"],
                  "windows_n": out["windows_n"]}, ensure_ascii=False))
raise SystemExit(0 if out["ok"] else 1)
