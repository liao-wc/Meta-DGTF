# -*- coding: utf-8 -*-
"""Three consecutive auto-policy MCP goals."""
from __future__ import annotations
import json, ssl, sys, time, urllib.request
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
TOKEN = (ROOT / "dgtf_memory" / ".access_token").read_text(encoding="utf-8").strip()
CTX = ssl._create_unverified_context(); BASE = "https://127.0.0.1:8765"
GF = ROOT / "dgtf_memory" / "autonomy" / "goals.json"

def post(action, extra=None):
    body = {"action": action}; body.update(extra or {})
    req = urllib.request.Request(BASE + "/api/autonomy?t=" + TOKEN,
        data=json.dumps(body).encode(), headers={"Content-Type": "application/json"},
        method="POST")
    with urllib.request.urlopen(req, context=CTX, timeout=30) as r:
        return json.loads(r.read().decode())

def goal(gid):
    try:
        for g in json.loads(GF.read_text(encoding="utf-8")).get("goals") or []:
            if g.get("id") == gid:
                return g
    except Exception:
        pass
    return {}

rows = []
for i in range(1, 4):
    r = post("add_goal", {"title": "MCP自动样本-%d" % i,
                          "objective": "帮我调用 MCP 工具 sa-desktop.desktop_windows",
                          "priority": 1})
    gid = (r.get("goal") or {}).get("id")
    post("run_once")
    end = time.time() + 90; g = {}
    while time.time() < end:
        time.sleep(3); g = goal(gid)
        if str(g.get("status")) in ("done", "failed", "blocked"):
            break
        if str(g.get("status")) == "pending" and int(g.get("attempts") or 0) == 0:
            post("run_once")
    meta = (g.get("result") or {}).get("meta") or {}
    h = meta.get("hybrid") or {}
    row = {"i": i, "status": g.get("status"), "attempts": g.get("attempts"),
           "mode": h.get("mode"), "first": h.get("first_arm"),
           "cost_policy": h.get("cost_policy"),
           "resolved": h.get("resolved_policy"),
           "reason": h.get("auto_reason"),
           "planner_arm": meta.get("planner_arm"),
           "elapsed_ms": meta.get("hybrid_elapsed_ms")}
    rows.append(row); print(json.dumps(row, ensure_ascii=False), flush=True)
ok = all(x["status"] == "done" and x["mode"] == "mcp_first"
         and x["resolved"] == "mcp_local" and x["first"] == "mcp" for x in rows)
out = {"ok": ok, "rows": rows}
(ROOT / "docs" / "reports" / "mcp_auto_samples_20261129.json").write_text(
    json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps({"ok": ok}, ensure_ascii=False))
raise SystemExit(0 if ok else 1)
