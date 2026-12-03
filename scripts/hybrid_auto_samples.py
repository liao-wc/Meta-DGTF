# -*- coding: utf-8 -*-
"""Auto policy samples with per-goal latency/token targets."""
from __future__ import annotations
import json, ssl, sys, time, urllib.request
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from dgtf_engine.sa.autonomy.goal_store import GoalStore
TOKEN = (ROOT / "dgtf_memory" / ".access_token").read_text(encoding="utf-8").strip()
BASE = "https://127.0.0.1:8765"; CTX = ssl._create_unverified_context()
GF = ROOT / "dgtf_memory" / "autonomy" / "goals.json"
TASK = "帮我读取 tmp/hybrid_local.txt 并说明内容"

def post(action, extra=None):
    body = {"action": action}; body.update(extra or {})
    req = urllib.request.Request(BASE + "/api/autonomy?t=" + TOKEN,
        data=json.dumps(body).encode(), headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, context=CTX, timeout=30) as r:
        return json.loads(r.read().decode())

def goal(gid):
    try:
        data = json.loads(GF.read_text(encoding="utf-8"))
    except Exception:
        return {}
    for g in data.get("goals") or []:
        if str(g.get("id")) == gid:
            return g
    return {}

def run_case(label, budget):
    r = post("add_goal", {"title": "AUTO-" + label, "objective": TASK, "priority": 1})
    gid = str((r.get("goal") or {}).get("id") or "")
    GoalStore(ROOT).patch(gid, {"hybrid_budget": budget})
    post("run_once")
    end = time.time() + 150; g = {}
    while time.time() < end:
        time.sleep(3); g = goal(gid)
        if str(g.get("status")) in ("done", "failed", "blocked"):
            break
        if str(g.get("status")) in ("pending", "") and int(g.get("attempts") or 0) >= 1:
            post("run_once")
    meta = ((g.get("result") or {}).get("meta") or {})
    hyb = meta.get("hybrid") or {}
    return {"label": label, "status": g.get("status"),
            "attempts": g.get("attempts"),
            "cost_policy": hyb.get("cost_policy"),
            "resolved": hyb.get("resolved_policy"),
            "reason": hyb.get("auto_reason"),
            "planner_arm": meta.get("planner_arm"),
            "arms": [x.get("arm") for x in hyb.get("arms") or []],
            "elapsed_ms": meta.get("hybrid_elapsed_ms"),
            "tokens": (meta.get("planner_usage") or {}).get("total_tokens")}

rows = []
for label, budget in (("lat1", {"max_latency_ms": 5000}),
                      ("lat2", {"max_latency_ms": 5000}),
                      ("tok", {"max_tokens": 500})):
    rows.append(run_case(label, budget))
    print(json.dumps(rows[-1], ensure_ascii=False), flush=True)
ok = all(x["status"] == "done" for x in rows) and all(
    x["resolved"] == "speed" for x in rows[:2]) and rows[2]["resolved"] == "cheap"
print(json.dumps({"ok": ok, "rows": rows}, ensure_ascii=False, indent=1))
raise SystemExit(0 if ok else 1)
