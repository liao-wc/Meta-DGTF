# -*- coding: utf-8 -*-
"""Sequential autonomy MCP goals with neutral titles."""
from __future__ import annotations
import json, ssl, sys, time, urllib.request
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from dgtf_engine.sa.autonomy.goal_store import GoalStore
TOKEN = (ROOT / "dgtf_memory" / ".access_token").read_text(encoding="utf-8").strip()
CTX = ssl._create_unverified_context(); BASE = "https://127.0.0.1:8765"
GF = ROOT / "dgtf_memory" / "autonomy" / "goals.json"
TASKS = [
    "帮我调用 MCP 工具 sa-desktop.desktop_windows",
    "帮我调用 MCP 工具 sa-desktop.desktop_shell 参数 " + json.dumps({"command": "echo MCP_SEQ_2"}, ensure_ascii=False),
    "帮我调用 MCP 工具 sa-desktop.desktop_shell 参数 " + json.dumps({"command": "echo MCP_SEQ_3"}, ensure_ascii=False),
    "帮我调用 MCP 工具 sa-desktop.desktop_windows",
    "帮我调用 MCP 工具 sa-desktop.desktop_shell 参数 " + json.dumps({"command": "echo MCP_SEQ_5"}, ensure_ascii=False),
]

def post(action, extra=None):
    body = {"action": action}; body.update(extra or {})
    req = urllib.request.Request(BASE + "/api/autonomy?t=" + TOKEN,
        data=json.dumps(body).encode(), headers={"Content-Type": "application/json"}, method="POST")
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

# cleanup old semantic-run goals
with GoalStore(ROOT)._xlock():
    data = GoalStore(ROOT)._load()
    data["goals"] = [g for g in data["goals"] if not str(g.get("title") or "").startswith("MCP连续")]
    GoalStore(ROOT)._data = data; GoalStore(ROOT)._save()

out = []
for i, task in enumerate(TASKS, 1):
    r = post("add_goal", {"title": "MCP任务-%d" % i, "objective": task, "priority": 1})
    gid = (r.get("goal") or {}).get("id")
    post("run_once")
    end = time.time() + 100; g = {}
    while time.time() < end:
        time.sleep(4); g = goal(gid)
        if str(g.get("status")) in ("done", "failed", "blocked"):
            break
        if str(g.get("status")) == "pending" and int(g.get("attempts") or 0) == 0:
            post("run_once")
    meta = (g.get("result") or {}).get("meta") or {}
    dnt = (g.get("result") or {}).get("dnt") or {}
    row = {"i": i, "status": g.get("status"), "attempts": g.get("attempts"),
           "substantive": dnt.get("substantive"),
           "layers": (dnt.get("layer_runtime") or {}).get("coverage_ratio"),
           "answer": str((g.get("result") or {}).get("answer") or "")[:240]}
    out.append(row); print(json.dumps(row, ensure_ascii=False), flush=True)
ok = len(out) == 5 and all(x["status"] == "done" and x["substantive"] for x in out)
res = {"ok": ok, "goals": out}
(ROOT / "docs" / "reports" / "autonomy_mcp_sequential_20261129.json").write_text(
    json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps({"ok": ok}, ensure_ascii=False))
raise SystemExit(0 if ok else 1)
