# -*- coding: utf-8 -*-
"""Five consecutive autonomy MCP goals via App API."""
from __future__ import annotations
import json, ssl, sys, time, urllib.request
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
TOKEN = (ROOT / "dgtf_memory" / ".access_token").read_text(encoding="utf-8").strip()
CTX = ssl._create_unverified_context()
BASE = "https://127.0.0.1:8765"
GF = ROOT / "dgtf_memory" / "autonomy" / "goals.json"

TASKS = [
    "帮我调用 MCP 工具 sa-desktop.desktop_windows",
    "帮我调用 MCP 工具 sa-desktop.desktop_shell 参数 " + json.dumps(
        {"command": "echo MCP_AUTO_2"}, ensure_ascii=False),
    "帮我调用 MCP 工具 sa-desktop.desktop_shell 参数 " + json.dumps(
        {"command": "echo MCP_AUTO_3"}, ensure_ascii=False),
    "帮我调用 MCP 工具 sa-desktop.desktop_windows",
    "帮我调用 MCP 工具 sa-desktop.desktop_shell 参数 " + json.dumps(
        {"command": "echo MCP_AUTO_5"}, ensure_ascii=False),
]

def post(action, extra=None):
    body = {"action": action}; body.update(extra or {})
    req = urllib.request.Request(BASE + "/api/autonomy?t=" + TOKEN,
        data=json.dumps(body).encode(), headers={"Content-Type": "application/json"},
        method="POST")
    with urllib.request.urlopen(req, context=CTX, timeout=30) as r:
        return json.loads(r.read().decode())

def goals():
    try:
        return json.loads(GF.read_text(encoding="utf-8")).get("goals") or []
    except Exception:
        return []

ids = []
for i, task in enumerate(TASKS, 1):
    r = post("add_goal", {"title": "MCP连续-%d" % i, "objective": task, "priority": 1})
    ids.append((r.get("goal") or {}).get("id"))
post("run_once")
end = time.time() + 240
while time.time() < end:
    time.sleep(4)
    rows = [g for g in goals() if g.get("id") in ids]
    sts = [str(g.get("status")) for g in rows]
    if len(rows) == len(ids) and all(s in ("done", "failed", "blocked") for s in sts):
        break
    if any(s == "pending" for s in sts):
        post("run_once")
result = []
for g in goals():
    if g.get("id") not in ids:
        continue
    meta = (g.get("result") or {}).get("meta") or {}
    dnt = (g.get("result") or {}).get("dnt") or {}
    result.append({"id": g.get("id"), "status": g.get("status"),
                   "attempts": g.get("attempts"),
                   "hybrid": (meta.get("hybrid") or {}).get("mode"),
                   "substantive": dnt.get("substantive"),
                   "layers": (dnt.get("layer_runtime") or {}).get("coverage_ratio"),
                   "answer": str((g.get("result") or {}).get("answer") or "")[:200]})
out = {"ok": len(result) == len(ids) and all(
        r["status"] == "done" and r["substantive"] for r in result),
       "count": len(result), "goals": result}
(ROOT / "docs" / "reports" / "autonomy_mcp_five_20261129.json").write_text(
    json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps(out, ensure_ascii=False, indent=1)[:3500])
raise SystemExit(0 if out["ok"] else 1)
