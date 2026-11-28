# -*- coding: utf-8 -*-
"""Internet scenario acceptance: search, API call, file download via App SA/MCP."""
from __future__ import annotations
import json, ssl, sys, urllib.request
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
TOKEN = (ROOT / "dgtf_memory" / ".access_token").read_text(encoding="utf-8").strip()
CTX = ssl._create_unverified_context()

def run(task):
    body = {"task": task, "mode": "auto", "dispatch": True,
            "native_control": True, "permission": "danger-full-access",
            "_skip_save": True}
    req = urllib.request.Request(
        "https://127.0.0.1:8765/api/super_agent/unified/run?t=" + TOKEN,
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, context=CTX, timeout=180) as r:
        d = json.loads(r.read().decode())
    run = d.get("run") or d
    return {"ok": bool(d.get("ok")), "status": run.get("status"),
            "backend": run.get("backend"),
            "final": str(run.get("final") or "")}

def mcp_task(cmd):
    return "调用 MCP 工具 sa-desktop.desktop_shell 参数 " + json.dumps(
        {"command": cmd}, ensure_ascii=False)

out = {}
# 1) web search
s = run("搜索 Meta-DGTF 道生三阶模型")
out["search"] = {"ok": s["ok"] and bool(s["final"]),
                 "status": s["status"], "backend": s["backend"],
                 "excerpt": s["final"][:500]}
# 2) public API
a = run(mcp_task("curl.exe -s https://httpbin.org/get"))
out["api"] = {"ok": a["ok"] and ('"url"' in a["final"] or "httpbin" in a["final"]),
              "status": a["status"], "excerpt": a["final"][:500]}
# 3) file download
p = ROOT / "tmp" / "internet_download.html"
if p.is_file():
    p.unlink()
d = run(mcp_task("curl.exe -s -o tmp/internet_download.html https://example.com"))
size = p.stat().st_size if p.is_file() else 0
out["download"] = {"ok": d["ok"] and size > 100, "status": d["status"],
                   "bytes": size, "excerpt": d["final"][:300]}
out["ok"] = all(out[k]["ok"] for k in ("search", "api", "download"))
dst = ROOT / "docs" / "reports" / "internet_scenarios_20261129.json"
dst.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps(out, ensure_ascii=False, indent=1)[:3500])
raise SystemExit(0 if out["ok"] else 1)
