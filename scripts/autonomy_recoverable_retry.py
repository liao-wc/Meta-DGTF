# -*- coding: utf-8 -*-
"""Natural recoverable retry: path blocked by a directory, then unblocked."""
from __future__ import annotations
import json, shutil, ssl, sys, time, urllib.request
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
TOKEN = (ROOT / "dgtf_memory" / ".access_token").read_text(encoding="utf-8").strip()
BASE = "https://127.0.0.1:8765"; CTX = ssl._create_unverified_context()
GF = ROOT / "dgtf_memory" / "autonomy" / "goals.json"
TARGET = ROOT / "tmp" / "recover_target.txt"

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

def wait(gid, want, limit=60):
    end = time.time() + limit; g = {}
    while time.time() < end:
        time.sleep(2); g = goal(gid)
        if str(g.get("status")) in want:
            break
    return g

if TARGET.exists():
    if TARGET.is_dir():
        shutil.rmtree(TARGET)
    else:
        TARGET.unlink()
TARGET.mkdir(parents=True)
r = post("add_goal", {"title": "验证真实可恢复重试",
                      "objective": "运行命令：python tmp/recover_writer.py",
                      "priority": 1})
gid = str((r.get("goal") or {}).get("id") or "")
post("run_once")
g1 = wait(gid, ("pending", "failed", "blocked", "done"), 60)
dnt1 = ((g1.get("result") or {}).get("dnt") or {})
rt1 = dnt1.get("layer_runtime") or {}
print(json.dumps({"phase": 1, "status": g1.get("status"),
                  "attempts": g1.get("attempts"),
                  "last_error": str(g1.get("last_error") or "")[:200],
                  "critical_missing": [x.get("layer") for x in (rt1.get("critical_missing") or [])]},
                 ensure_ascii=False))
# 解除临时阻塞
if TARGET.is_dir():
    shutil.rmtree(TARGET)
time.sleep(2)
post("run_once")
g2 = wait(gid, ("done", "failed", "blocked"), 90)
meta = ((g2.get("result") or {}).get("meta") or {}).get("autonomy_policy") or {}
ans = str((g2.get("result") or {}).get("answer") or "")
print(json.dumps({"phase": 2, "status": g2.get("status"),
                  "attempts": g2.get("attempts"),
                  "retry_hints": len(meta.get("retry_hints") or []),
                  "answer": ans[:200]}, ensure_ascii=False))
from dgtf_engine.sa.autonomy.memory import MemoryStore
st = MemoryStore(ROOT).stats()
print(json.dumps({k: st.get(k) for k in
                  ("retry_hint_runs", "retry_hint_done", "retry_hint_rate")},
                 ensure_ascii=True))
ok = (g1.get("status") == "pending" and g2.get("status") == "done"
      and len(meta.get("retry_hints") or []) > 0)
print(json.dumps({"ok": ok}, ensure_ascii=False))
raise SystemExit(0 if ok else 1)
