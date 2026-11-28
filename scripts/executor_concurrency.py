# -*- coding: utf-8 -*-
"""Concurrent run_once stress with 3 simultaneous MCP goals."""
from __future__ import annotations
import json, ssl, sys, time, urllib.request
from concurrent.futures import ThreadPoolExecutor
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

ids = []
for i in range(1, 4):
    r = post("add_goal", {"title": "并发执行-%d" % i,
                          "objective": "帮我调用 MCP 工具 sa-desktop.desktop_windows",
                          "priority": 1})
    ids.append((r.get("goal") or {}).get("id"))

# burst 6 run_once concurrently
with ThreadPoolExecutor(max_workers=6) as ex:
    list(ex.map(lambda _: post("run_once"), range(6)))

end = time.time() + 120
while time.time() < end:
    time.sleep(3)
    rows = [goal(x) for x in ids]
    sts = [str(g.get("status")) for g in rows]
    if all(s in ("done", "failed", "blocked") for s in sts):
        break
    if any(s == "pending" for s in sts):
        post("run_once")

rows = [goal(x) for x in ids]
res = {"ok": len(rows) == 3 and all(g.get("status") == "done" for g in rows),
       "rows": [{"id": g.get("id"), "title": g.get("title"),
                 "status": g.get("status"), "attempts": g.get("attempts")}
                for g in rows]}
try:
    with urllib.request.urlopen(BASE + "/api/health?t=" + TOKEN,
                                context=CTX, timeout=20) as r:
        h = json.loads(r.read().decode())
    res["health_ok"] = bool(h.get("ok"))
    res["warnings"] = h.get("warnings")
except Exception as exc:  # noqa: BLE001
    res["health_ok"] = False
    res["health_error"] = str(exc)[:200]
res["ok"] = res["ok"] and res.get("health_ok", False)
(ROOT / "docs" / "reports" / "executor_concurrency_20261129.json").write_text(
    json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps(res, ensure_ascii=False, indent=1))
raise SystemExit(0 if res["ok"] else 1)
