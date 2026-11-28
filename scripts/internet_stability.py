# -*- coding: utf-8 -*-
"""20-minute internet stability: direct HTTPS + App SA -> MCP -> external."""
from __future__ import annotations
import json, ssl, sys, time, urllib.request
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
TOKEN = (ROOT / "dgtf_memory" / ".access_token").read_text(encoding="utf-8").strip()
CTX = ssl._create_unverified_context()
MINUTES = int(sys.argv[1] if len(sys.argv) > 1 else 20)
INTERVAL = int(sys.argv[2] if len(sys.argv) > 2 else 40)

def direct():
    t = time.time()
    try:
        with urllib.request.urlopen("https://example.com", context=CTX, timeout=30) as r:
            return {"ok": 200 <= int(r.status) < 400, "status": int(r.status),
                    "ms": round((time.time() - t) * 1000)}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": type(exc).__name__ + ": " + str(exc)[:200],
                "ms": round((time.time() - t) * 1000)}

def app_mcp():
    t = time.time()
    cmd = "curl.exe -s -I https://example.com"
    task = "调用 MCP 工具 sa-desktop.desktop_shell 参数 " + json.dumps(
        {"command": cmd}, ensure_ascii=False)
    body = {"task": task, "mode": "auto", "dispatch": True,
            "native_control": True, "permission": "danger-full-access",
            "_skip_save": True}
    req = urllib.request.Request(
        "https://127.0.0.1:8765/api/super_agent/unified/run?t=" + TOKEN,
        data=json.dumps(body).encode(), headers={"Content-Type": "application/json"},
        method="POST")
    try:
        with urllib.request.urlopen(req, context=CTX, timeout=120) as r:
            d = json.loads(r.read().decode())
        run = d.get("run") or d
        final = str(run.get("final") or "")
        return {"ok": bool(d.get("ok")) and "200 OK" in final,
                "status": run.get("status"), "backend": run.get("backend"),
                "ms": round((time.time() - t) * 1000)}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": type(exc).__name__ + ": " + str(exc)[:200],
                "ms": round((time.time() - t) * 1000)}

samples = []
end = time.time() + MINUTES * 60
while time.time() < end:
    row = {"at": time.strftime("%Y-%m-%dT%H:%M:%S"), "direct": direct(),
           "app_mcp": app_mcp()}
    samples.append(row)
    print(json.dumps(row, ensure_ascii=False), flush=True)
    time.sleep(INTERVAL)
ok = sum(1 for s in samples if s["direct"].get("ok") and s["app_mcp"].get("ok"))
out = {"schema": "meta_dgtf.internet_stability.v1", "minutes": MINUTES,
       "samples": len(samples), "ok_samples": ok,
       "ok": bool(samples) and ok == len(samples),
       "avg_direct_ms": round(sum(s["direct"].get("ms", 0) for s in samples) / max(1, len(samples)), 1),
       "avg_app_mcp_ms": round(sum(s["app_mcp"].get("ms", 0) for s in samples) / max(1, len(samples)), 1),
       "tail": samples[-3:]}
(ROOT / "docs" / "reports" / "internet_stability_20261129.json").write_text(
    json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps({k: out[k] for k in ("ok", "samples", "ok_samples",
                                     "avg_direct_ms", "avg_app_mcp_ms")},
                 ensure_ascii=False))
raise SystemExit(0 if out["ok"] else 1)
