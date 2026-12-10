# -*- coding: utf-8 -*-
"""Concurrent MCP calls + audit chain integrity."""
from __future__ import annotations
import json, subprocess, sys
from pathlib import Path
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:  # noqa: BLE001
    pass
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
WORKERS = 6
procs = []
for i in range(WORKERS):
    procs.append(subprocess.Popen(
        [sys.executable, "-u", str(ROOT / "scripts" / "mcp_external_client.py"),
         str(ROOT / "configs" / "mcp_desktop.json"),
         "desktop_windows", "{}"],
        cwd=str(ROOT), stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
        text=True, encoding="utf-8", errors="replace",
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)))
outs = [p.communicate(timeout=180) for p in procs]
ok_calls = 0
for out, _err in outs:
    try:
        if json.loads(out).get("ok"):
            ok_calls += 1
    except Exception:  # noqa: BLE001
        pass
from dgtf_engine.sa.arch import action_governor as ag
v = ag.verify_audit()
out = {"ok": ok_calls == WORKERS and bool(v.get("ok")),
       "workers": WORKERS, "mcp_ok": ok_calls,
       "audit_ok": bool(v.get("ok")), "audit_rows": v.get("rows"),
       "broken": v.get("broken")}
(ROOT / "docs" / "reports" /
 "audit_concurrency_mcp_20261129.json").write_text(
    json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps(out, ensure_ascii=False, indent=1))
raise SystemExit(0 if out["ok"] else 1)
