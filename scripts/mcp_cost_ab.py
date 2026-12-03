# -*- coding: utf-8 -*-
"""A/B: same MCP task normal vs prefer_cheap."""
from __future__ import annotations
import json, ssl, sys, time, urllib.request
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from dgtf_engine.sa.autonomy.goal_store import GoalStore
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

out = []
for label, cheap in (("normal", False), ("cheap", True)):
    r = post("add_goal", {"title": "MCP成本对照-" + label,
                          "objective": "帮我调用 MCP 工具 sa-desktop.desktop_windows",
                          "priority": 1})
    gid = (r.get("goal") or {}).get("id")
    if cheap:
        GoalStore(ROOT).patch(gid, {"prefer_cheap": True})
    post("run_once")
    end = time.time() + 100; g = {}
    while time.time() < end:
        time.sleep(3); g = goal(gid)
        if str(g.get("status")) in ("done", "failed", "blocked"):
            break
        if str(g.get("status")) == "pending" and int(g.get("attempts") or 0) == 0:
            post("run_once")
    meta = (g.get("result") or {}).get("meta") or {}
    hyb = meta.get("hybrid") or {}
    row = {"label": label, "status": g.get("status"), "attempts": g.get("attempts"),
           "mode": hyb.get("mode"), "first": hyb.get("first_arm"),
           "arms": [x.get("arm") for x in hyb.get("arms") or []],
           "budget": hyb.get("budget"),
           "planner_arm": meta.get("planner_arm"),
           "elapsed_ms": meta.get("hybrid_elapsed_ms"),
           "answer": str((g.get("result") or {}).get("answer") or "")[:160]}
    out.append(row); print(json.dumps(row, ensure_ascii=False), flush=True)
ok = all(x["status"] == "done" and x["mode"] == "mcp_first"
         and x["first"] == "mcp" for x in out)
res = {"ok": ok, "rows": out}
(ROOT / "docs" / "reports" / "mcp_cost_ab_20261129.json").write_text(
    json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps({"ok": ok}, ensure_ascii=False))
raise SystemExit(0 if ok else 1)
