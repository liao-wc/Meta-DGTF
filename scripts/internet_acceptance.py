# -*- coding: utf-8 -*-
"""Internet reachability acceptance: direct HTTPS + App SA -> MCP -> curl."""
from __future__ import annotations
import json, ssl, subprocess, sys, urllib.request
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

def direct():
    try:
        ctx = ssl._create_unverified_context()
        with urllib.request.urlopen("https://example.com", context=ctx,
                                    timeout=30) as r:
            return {"ok": 200 <= int(r.status) < 400, "status": int(r.status)}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": type(exc).__name__ + ": " + str(exc)[:200]}

def app_sa_mcp():
    token = (ROOT / "dgtf_memory" / ".access_token").read_text(encoding="utf-8").strip()
    ctx = ssl._create_unverified_context()
    cmd = "curl.exe -s -I https://example.com"
    task = "调用 MCP 工具 sa-desktop.desktop_shell 参数 " + json.dumps(
        {"command": cmd}, ensure_ascii=False)
    body = {"task": task, "mode": "auto", "dispatch": True,
            "native_control": True, "permission": "danger-full-access",
            "_skip_save": True}
    req = urllib.request.Request(
        "https://127.0.0.1:8765/api/super_agent/unified/run?t=" + token,
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, context=ctx, timeout=120) as r:
            d = json.loads(r.read().decode())
        run = d.get("run") or d
        final = str(run.get("final") or "")
        return {"ok": bool(d.get("ok")) and "200 OK" in final,
                "status": run.get("status"), "backend": run.get("backend"),
                "excerpt": final[:800]}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": type(exc).__name__ + ": " + str(exc)[:200]}

def external_mcp():
    p = subprocess.run([sys.executable, str(ROOT / "scripts" / "mcp_external_client.py"),
                        str(ROOT / "configs" / "mcp_desktop.json"),
                        "desktop_windows", "{}"],
                       capture_output=True, text=True, encoding="utf-8",
                       errors="replace", timeout=120)
    try:
        d = json.loads(p.stdout)
        return {"ok": bool(d.get("ok")), "tools": len(d.get("tools") or [])}
    except Exception:  # noqa: BLE001
        return {"ok": False, "stderr": (p.stderr or "")[:300]}

out = {"schema": "meta_dgtf.internet_acceptance.v1",
       "direct_https": direct(), "app_sa_mcp": app_sa_mcp(),
       "external_mcp": external_mcp()}
out["ok"] = all(out[k].get("ok") for k in
                ("direct_https", "app_sa_mcp", "external_mcp"))
dst = ROOT / "docs" / "reports" / "internet_acceptance_20261129.json"
dst.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps(out, ensure_ascii=False, indent=1)[:3000])
raise SystemExit(0 if out["ok"] else 1)
