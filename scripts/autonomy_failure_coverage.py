# -*- coding: utf-8 -*-
"""Run a doomed real goal and inspect engine layer coverage/attribution."""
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

r = post("add_goal", {"title": "验证失败层覆盖",
                      "objective": "修复 tools/does_not_exist_cov.py：把「A」替换为「B」",
                      "priority": 1})
gid = str((r.get("goal") or {}).get("id") or "")
post("run_once")
deadline = time.time() + 180
g = {}
while time.time() < deadline:
    time.sleep(3)
    g = goal(gid)
    if str(g.get("status")) in ("failed", "blocked", "done"):
        break
    if str(g.get("status")) in ("pending", ""):
        post("run_once")
dnt = ((g.get("result") or {}).get("dnt") or {})
rt = dnt.get("layer_runtime") or {}
la = dnt.get("layer_attribution") or {}
out = {"id": gid, "status": g.get("status"), "attempts": g.get("attempts"),
       "last_error": str(g.get("last_error") or "")[:400],
       "dnt_ok": dnt.get("ok"), "dnt_reason": str(dnt.get("reason") or "")[:400],
       "observed": sorted((rt.get("observed") or {}).keys()),
       "critical_missing": rt.get("critical_missing") or [],
       "failed_layers": [str(x.get("layer")) for x in (la.get("failed_layers") or [])],
       "tool_empty_layers": [str(x.get("layer")) for x in (la.get("tool_empty_layers") or [])]}
print(json.dumps(out, ensure_ascii=False, indent=1))
ok = (out["status"] in ("failed", "blocked") and out["dnt_ok"] is False)
raise SystemExit(0 if ok else 1)
