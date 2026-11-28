# -*- coding: utf-8 -*-
"""Run 3 real action goals sequentially and report 11-layer runtime coverage."""
from __future__ import annotations
import json, ssl, time, urllib.request
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
TOKEN = (ROOT / "dgtf_memory" / ".access_token").read_text(encoding="utf-8").strip()
BASE = "https://127.0.0.1:8765"
CTX = ssl._create_unverified_context()
GF = ROOT / "dgtf_memory" / "autonomy" / "goals.json"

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

GOALS = [
    ("cov-write-run",
     "创建 tools/cov_probe.py，内容：print('COV_RUN_OK')\n"
     "并运行命令：python tools/cov_probe.py"),
    ("cov-file-patch",
     "修复 tools/cov_probe.py：把「print('COV_RUN_OK')」"
     "替换为「print('COV_PATCH_OK')」"),
    ("cov-run-patched", "运行命令：python tools/cov_probe.py"),
]
res = []
for title, objective in GOALS:
    r = post("add_goal", {"title": "[" + title + "]", "objective": objective, "priority": 1})
    gid = str((r.get("goal") or {}).get("id") or "")
    post("run_once")
    deadline = time.time() + 120
    g = {}
    while time.time() < deadline:
        time.sleep(3)
        g = goal(gid)
        if str(g.get("status")) in ("done", "failed", "blocked"):
            break
        if str(g.get("status")) in ("pending", ""):
            post("run_once")
    rt = (((g.get("result") or {}).get("dnt") or {}).get("layer_runtime") or {})
    obs = rt.get("observed") or {}
    res.append({"title": title, "status": g.get("status"),
                "observed": sorted(obs.keys()), "coverage": rt.get("coverage_ratio"),
                "critical_missing": rt.get("critical_missing") or []})
    print(json.dumps(res[-1], ensure_ascii=False), flush=True)
ok = all(x["status"] == "done" and len(x["observed"]) == 11 and not x["critical_missing"] for x in res)
print(json.dumps({"ok": ok, "passed": sum(1 for x in res if x["status"] == "done"),
                  "total": len(res), "results": res}, ensure_ascii=False, indent=1))
raise SystemExit(0 if ok else 1)
