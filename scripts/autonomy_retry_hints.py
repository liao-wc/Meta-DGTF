# -*- coding: utf-8 -*-
"""Verify the second attempt carries DNT critical-layer retry hints."""
from __future__ import annotations
import json, ssl, time, urllib.request
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
TOKEN = (ROOT / "dgtf_memory" / ".access_token").read_text(encoding="utf-8").strip()
BASE = "https://127.0.0.1:8765"; CTX = ssl._create_unverified_context()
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

def wait(gid, limit=120):
    end = time.time() + limit
    g = {}
    while time.time() < end:
        time.sleep(3)
        g = goal(gid)
        if str(g.get("status")) in ("done", "failed", "blocked", "pending"):
            if str(g.get("status")) == "pending" and int(g.get("attempts") or 0) > 0:
                break
    return g

r = post("add_goal", {"title": "验证补证提示",
                      "objective": "修复 tools/does_not_exist_hint.py：把「A」替换为「B」",
                      "priority": 1})
gid = str((r.get("goal") or {}).get("id") or "")
post("run_once")
g1 = wait(gid)
meta1 = ((g1.get("result") or {}).get("meta") or {}).get("autonomy_policy") or {}
print(json.dumps({"attempt": 1, "status": g1.get("status"),
                  "retry_hints": meta1.get("retry_hints") or []}, ensure_ascii=False))
post("run_once")
g2 = wait(gid)
meta2 = ((g2.get("result") or {}).get("meta") or {}).get("autonomy_policy") or {}
hints = meta2.get("retry_hints") or []
print(json.dumps({"attempt": 2, "status": g2.get("status"),
                  "retry_hints": hints}, ensure_ascii=False))
ok = any("运行时关键层缺失" in h for h in hints) and any("补证据动作" in h for h in hints)
print(json.dumps({"ok": ok, "hint_count": len(hints)}, ensure_ascii=False))
raise SystemExit(0 if ok else 1)
