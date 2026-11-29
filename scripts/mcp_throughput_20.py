# -*- coding: utf-8 -*-
"""20 consecutive autonomy MCP goals: sequential, 20/20 verifiable."""
from __future__ import annotations
import json, ssl, sys, time, urllib.request
from pathlib import Path
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:  # noqa: BLE001
    pass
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
for i in range(1, 21):
    task = ("帮我调用 MCP 工具 sa-desktop.desktop_windows" if i % 2
            else "帮我调用 MCP 工具 sa-desktop.desktop_shell 参数 " +
                 json.dumps({"command": "echo MCP_T%d" % i}, ensure_ascii=False))
    r = post("add_goal", {"title": "MCP吞吐-%02d" % i, "objective": task,
                          "priority": 1})
    gid = (r.get("goal") or {}).get("id")
    for _retry in range(3):
        if gid:
            break
        time.sleep(1)
        r = post("add_goal", {"title": "MCP吞吐-%02d" % i,
                              "objective": task, "priority": 1})
        gid = (r.get("goal") or {}).get("id")
    post("run_once")
    end = time.time() + 150; g = {}
    while time.time() < end:
        time.sleep(2); g = goal(gid)
        st = str(g.get("status"))
        if st in ("done", "failed", "blocked"):
            break
        if st == "pending" and int(g.get("attempts") or 0) == 0:
            post("run_once")
    meta = (g.get("result") or {}).get("meta") or {}
    dnt = (g.get("result") or {}).get("dnt") or {}
    row = {"i": i, "id": gid, "status": g.get("status"),
           "attempts": g.get("attempts"),
           "planner_arm": meta.get("planner_arm"),
           "elapsed_ms": meta.get("hybrid_elapsed_ms"),
           "substantive": dnt.get("substantive")}
    rows.append(row); print(json.dumps(row, ensure_ascii=False), flush=True)

lat = [x["elapsed_ms"] for x in rows if x["elapsed_ms"]]
out = {"ok": len(rows) == 20 and all(
           x["status"] == "done" and x["substantive"] and
           x["planner_arm"] == "mcp" for x in rows),
       "count": len(rows),
       "done": sum(1 for x in rows if x["status"] == "done"),
       "mcp_arm": sum(1 for x in rows if x["planner_arm"] == "mcp"),
       "avg_elapsed_ms": round(sum(lat) / max(1, len(lat)), 1),
       "max_elapsed_ms": max(lat) if lat else 0,
       "rows": rows}
(ROOT / "docs" / "reports" / "mcp_throughput_20_20261129.json").write_text(
    json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps({k: out[k] for k in ("ok", "count", "done", "mcp_arm",
                                     "avg_elapsed_ms", "max_elapsed_ms")},
                 ensure_ascii=False))
raise SystemExit(0 if out["ok"] else 1)
