# -*- coding: utf-8 -*-
"""One consolidated system state snapshot for acceptance."""
from __future__ import annotations
import json, ssl, sys, urllib.request
from pathlib import Path
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:  # noqa: BLE001
    pass
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
TOKEN = (ROOT / "dgtf_memory" / ".access_token").read_text(encoding="utf-8").strip()
CTX = ssl._create_unverified_context()
out = {}

def get(path, timeout=20):
    with urllib.request.urlopen("https://127.0.0.1:8765" + path +
                                "?t=" + TOKEN, context=CTX,
                                timeout=timeout) as r:
        return json.loads(r.read().decode())

try:
    h = get("/api/health")
    out["app"] = h.get("app")
    out["health"] = {"ok": h.get("ok"), "warnings": h.get("warnings"),
                     "checks": h.get("checks")}
    out["storage"] = h.get("storage_consistency")
except Exception as exc:  # noqa: BLE001
    out["app"] = {"error": str(exc)[:200]}

try:
    s = get("/api/autonomy")
    out["autonomy"] = {"ok": s.get("ok"), "state": s.get("state"),
                       "stats": s.get("stats"),
                       "sensors": s.get("sensors_summary")}
except Exception as exc:  # noqa: BLE001
    out["autonomy"] = {"ok": False, "error": str(exc)[:200]}

try:
    from dgtf_engine.sa.arch import action_governor as ag
    out["audit"] = ag.verify_audit()
except Exception as exc:  # noqa: BLE001
    out["audit"] = {"ok": False, "error": str(exc)[:200]}

try:
    from dgtf_super_agent.src.sa_mcp_server import TOOLS
    from dgtf_super_agent.src.sa_desktop_mcp import _register
    out["mcp"] = {"sa_tools": len(TOOLS),
                  "desktop_tools": len(_register() or [])}
except Exception as exc:  # noqa: BLE001
    out["mcp"] = {"error": str(exc)[:200]}

gp = ROOT / "dgtf_memory" / "autonomy" / "goals.json"
try:
    g = json.loads(gp.read_text(encoding="utf-8"))
    rows = g.get("goals") or []
    out["goals"] = {"total": len(rows),
                    "done": sum(1 for x in rows if x.get("status") == "done"),
                    "failed": sum(1 for x in rows if x.get("status") == "failed"),
                    "pending": sum(1 for x in rows if x.get("status") == "pending")}
except Exception as exc:  # noqa: BLE001
    out["goals"] = {"error": str(exc)[:200]}

out["ok"] = (bool((out.get("health") or {}).get("ok"))
             and bool((out.get("audit") or {}).get("ok"))
             and bool((out.get("storage") or {}).get("ok")))
(ROOT / "docs" / "reports" / "final_state_20261129.json").write_text(
    json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps(out, ensure_ascii=False, indent=1)[:5000])
raise SystemExit(0 if out["ok"] else 1)
