# -*- coding: utf-8 -*-
"""Three natural transient-failure samples: first fails, retry with hints succeeds."""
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

def clean_target():
    if TARGET.is_dir():
        shutil.rmtree(TARGET)
    elif TARGET.exists():
        TARGET.unlink()

rows = []
for i in range(3):
    clean_target()
    TARGET.mkdir(parents=True)
    r = post("add_goal", {"title": "可恢复样本%d" % (i + 1),
                          "objective": "运行命令：python tmp/recover_writer.py",
                          "priority": 1})
    gid = str((r.get("goal") or {}).get("id") or "")
    post("run_once")
    g1 = wait(gid, ("pending", "failed", "blocked", "done"), 60)
    clean_target()
    time.sleep(2)
    post("run_once")
    g2 = wait(gid, ("done", "failed", "blocked"), 90)
    meta = ((g2.get("result") or {}).get("meta") or {}).get("autonomy_policy") or {}
    rows.append({"sample": i + 1, "first": g1.get("status"),
                 "second": g2.get("status"),
                 "hints": len(meta.get("retry_hints") or [])})
    print(json.dumps(rows[-1], ensure_ascii=False), flush=True)
from dgtf_engine.sa.autonomy.memory import MemoryStore
st = MemoryStore(ROOT).stats()
ok = all(x["first"] in ("pending", "failed") and x["second"] == "done" for x in rows)
print(json.dumps({"ok": ok, "passed": sum(1 for x in rows if x["second"] == "done"),
                  "total": len(rows), "rows": rows,
                  "retry_hint_runs": st.get("retry_hint_runs"),
                  "retry_hint_done": st.get("retry_hint_done"),
                  "retry_hint_rate": st.get("retry_hint_rate")},
                 ensure_ascii=False, indent=1))
raise SystemExit(0 if ok else 1)
