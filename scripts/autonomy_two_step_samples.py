# -*- coding: utf-8 -*-
"""Two real replace-and-confirm goals through autonomy two-step execution."""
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

CASES = [
    ("替换样本1", "tmp/two_step_a.txt", "A", "B"),
    ("替换样本2", "tmp/two_step_b.txt", "HELLO", "WORLD"),
]
rows = []
for title, path, old, new in CASES:
    p = ROOT / path
    p.write_text(old, encoding="utf-8")
    obj = "将 %s 里的 %s 替换为 %s，并确认替换后内容。" % (path, old, new)
    r = post("add_goal", {"title": title, "objective": obj, "priority": 1})
    gid = str((r.get("goal") or {}).get("id") or "")
    post("run_once")
    end = time.time() + 180; g = {}
    while time.time() < end:
        time.sleep(4); g = goal(gid)
        if str(g.get("status")) in ("done", "failed", "blocked", "pending"):
            if str(g.get("status")) != "pending" or int(g.get("attempts") or 0) >= 1:
                break
    if str(g.get("status")) == "pending":
        post("run_once")
        end = time.time() + 180
        while time.time() < end:
            time.sleep(4); g = goal(gid)
            if str(g.get("status")) in ("done", "failed", "blocked"):
                break
    dnt = ((g.get("result") or {}).get("dnt") or {})
    obs = sorted((((dnt.get("layer_runtime") or {}).get("observed")) or {}).keys())
    rows.append({"title": title, "status": g.get("status"),
                 "attempts": g.get("attempts"),
                 "file": p.read_text(encoding="utf-8").strip(),
                 "expected": new,
                 "dnt_ok": dnt.get("ok"), "covered": len(obs)})
    print(json.dumps(rows[-1], ensure_ascii=False), flush=True)
ok = all(x["status"] == "done" and x["file"] == x["expected"] for x in rows)
print(json.dumps({"ok": ok, "passed": sum(1 for x in rows if x["status"] == "done"),
                  "total": len(rows), "rows": rows}, ensure_ascii=False, indent=1))
raise SystemExit(0 if ok else 1)
