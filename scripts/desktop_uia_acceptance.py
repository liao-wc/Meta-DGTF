# -*- coding: utf-8 -*-
"""Acceptance: desktop UI Automation direct control (no screenshot/OCR)."""
from __future__ import annotations
import json, subprocess, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TARGET = ROOT / "tmp" / "mcp_uia_accept.txt"
TOKEN = "UIA_ACCEPT_OK"
TARGET.parent.mkdir(parents=True, exist_ok=True)
TARGET.write_text("UIA_ACCEPT_ORIGINAL", encoding="utf-8")
# 清掉上次残留、仍持有旧内容的同名 Notepad 窗口，保证 read_before 可复现。
try:
    subprocess.run([
        "powershell", "-NoProfile", "-Command",
        "Get-CimInstance Win32_Process | Where-Object {$_.Name -match 'Notepad' "
        "-and $_.CommandLine -match 'mcp_uia_accept'} | "
        "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }"
    ], capture_output=True, timeout=20)
    time.sleep(1.0)
except Exception:
    pass

CALLS = [
    ["desktop_open_path", {"path": str(TARGET.resolve())}],
    ["__sleep__", {"seconds": 3}],
    ["desktop_ui_tree", {"title": "mcp_uia_accept", "depth": 4, "limit": 60}],
    ["desktop_ui_get_text", {"title": "mcp_uia_accept"}],
    ["desktop_ui_set_text", {"title": "mcp_uia_accept", "text": TOKEN}],
    ["desktop_ui_get_text", {"title": "mcp_uia_accept"}],
    ["desktop_hotkey", {"keys": ["ctrl", "s"]}],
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
# __sleep__ 是客户端侧执行，不出现在 calls 里，索引从 tree 开始。
tree = rows[1] if len(rows) > 1 else {}
get1 = rows[2] if len(rows) > 2 else {}
setr = rows[3] if len(rows) > 3 else {}
get2 = rows[4] if len(rows) > 4 else {}
save = rows[5] if len(rows) > 5 else {}
time.sleep(1)
disk = TARGET.read_text(encoding="utf-8", errors="replace") if TARGET.is_file() else ""
out = {"ok": bool(d.get("ok")) and bool(tree.get("ok"))
       and (tree.get("count") or 0) > 0
       and get1.get("text") == "UIA_ACCEPT_ORIGINAL"
       and bool(setr.get("ok")) and get2.get("text") == TOKEN
       and bool(save.get("ok")) and disk == TOKEN,
       "tree_ok": tree.get("ok"), "tree_count": tree.get("count"),
       "read_before": get1.get("text"), "set_method": setr.get("method"),
       "read_after": get2.get("text"), "save_ok": save.get("ok"),
       "disk": disk}
(ROOT / "docs" / "reports" / "desktop_uia_acceptance_20261129.json").write_text(
    json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
try:
    subprocess.run(["taskkill", "/IM", "notepad.exe", "/F"],
                   capture_output=True, timeout=15)
except Exception:
    pass
print(json.dumps({k: out[k] for k in ("ok", "tree_count", "read_before",
                                     "set_method", "read_after", "disk")},
                 ensure_ascii=False))
raise SystemExit(0 if out["ok"] else 1)
