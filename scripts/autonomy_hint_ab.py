# -*- coding: utf-8 -*-
"""A/B: retry with and without DNT hint injection on a transient failure."""
from __future__ import annotations
import json, shutil, ssl, sys, time, urllib.request
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from dgtf_engine.sa.autonomy.goal_store import GoalStore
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

def clean():
    if TARGET.is_dir():
        shutil.rmtree(TARGET)
    elif TARGET.exists():
        TARGET.unlink()

def run_case(label, no_hints):
    clean(); TARGET.mkdir(parents=True)
    r = post("add_goal", {"title": "AB-" + label,
                          "objective": "运行命令：python tmp/recover_writer.py",
                          "priority": 1})
    gid = str((r.get("goal") or {}).get("id") or "")
    post("run_once")
    g1 = wait(gid, ("pending", "failed", "blocked", "done"), 60)
    if no_hints:
        GoalStore(ROOT).patch(gid, {"no_retry_hints": True})
    clean(); time.sleep(2)
    post("run_once")
    g2 = wait(gid, ("done", "failed", "blocked"), 90)
    meta = ((g2.get("result") or {}).get("meta") or {}).get("autonomy_policy") or {}
    return {"label": label, "no_hints": no_hints,
            "first": g1.get("status"), "second": g2.get("status"),
            "hints": len(meta.get("retry_hints") or [])}

a = run_case("with-hints", False)
print(json.dumps(a, ensure_ascii=False), flush=True)
b = run_case("no-hints", True)
print(json.dumps(b, ensure_ascii=False), flush=True)
ok = a["second"] == "done" and b["second"] == "done" and a["hints"] > 0 and b["hints"] == 0
print(json.dumps({"ok": ok, "a": a, "b": b,
                  "gain": (1 if a["second"] == "done" else 0)
                          - (1 if b["second"] == "done" else 0)},
                 ensure_ascii=False, indent=1))
raise SystemExit(0 if ok else 1)
