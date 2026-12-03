# -*- coding: utf-8 -*-
"""Controlled experiment: a hint-carrying retry can complete."""
from __future__ import annotations
import json, ssl, time, urllib.request
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from dgtf_engine.sa.autonomy.goal_store import GoalStore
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

def wait_status(gid, want, limit=90):
    end = time.time() + limit; g = {}
    while time.time() < end:
        time.sleep(2); g = goal(gid)
        if str(g.get("status")) in want:
            break
    return g

r = post("add_goal", {"title": "验证提示后恢复",
                      "objective": "修复 tools/does_not_exist_recover.py：把「A」替换为「B」",
                      "priority": 1})
gid = str((r.get("goal") or {}).get("id") or "")
post("run_once")
g1 = wait_status(gid, ("pending", "failed", "blocked", "done"))
dnt1 = ((g1.get("result") or {}).get("dnt") or {})
crit = (dnt1.get("layer_runtime") or {}).get("critical_missing") or []
print(json.dumps({"phase": "first", "status": g1.get("status"),
                  "critical_missing": [x.get("layer") for x in crit]}, ensure_ascii=False))
# 受控实验：目标仍是同一个，但把可执行动作改成可完成的 shell 任务
st = GoalStore(ROOT)
st.patch(gid, {"objective": "运行命令：echo RETRY_RECOVERED"})
post("run_once")
g2 = wait_status(gid, ("done", "failed", "blocked"))
meta = ((g2.get("result") or {}).get("meta") or {}).get("autonomy_policy") or {}
hints = meta.get("retry_hints") or []
print(json.dumps({"phase": "second", "status": g2.get("status"),
                  "retry_hints": hints,
                  "answer": str((g2.get("result") or {}).get("answer") or "")[:200]},
                 ensure_ascii=False))
from dgtf_engine.sa.autonomy.memory import MemoryStore
print(json.dumps(MemoryStore(ROOT).stats(), ensure_ascii=True)[:800])
ok = g2.get("status") == "done" and bool(hints)
print(json.dumps({"ok": ok, "hint_count": len(hints)}, ensure_ascii=False))
raise SystemExit(0 if ok else 1)
