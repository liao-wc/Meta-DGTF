# -*- coding: utf-8 -*-
"""Real doomed goal: hints should appear on retries but never fake success."""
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

r = post("add_goal", {"title": "验证提示重试不虚增",
                      "objective": "修复 tools/does_not_exist_retry.py：把「A」替换为「B」",
                      "priority": 1})
gid = str((r.get("goal") or {}).get("id") or "")
post("run_once")
rows = []; last = None
for i in range(3):
    end = time.time() + 90
    g = {}
    while time.time() < end:
        time.sleep(2); g = goal(gid)
        if str(g.get("status")) in ("pending", "failed", "blocked", "done"):
            if str(g.get("status")) != "pending" or int(g.get("attempts") or 0) >= i + 1:
                break
    meta = ((g.get("result") or {}).get("meta") or {}).get("autonomy_policy") or {}
    hints = meta.get("retry_hints") or []
    rows.append({"attempt": i + 1, "status": g.get("status"),
                 "hints": len(hints), "has_missing": any("关键层缺失" in h for h in hints),
                 "has_action": any("补证据动作" in h for h in hints)})
    print(json.dumps(rows[-1], ensure_ascii=False), flush=True)
    last = g
    if str(g.get("status")) in ("failed", "blocked", "done"):
        break
    post("run_once")
from dgtf_engine.sa.autonomy.memory import MemoryStore
stats = MemoryStore(ROOT).stats()
print(json.dumps(stats, ensure_ascii=True)[:900])
ok = (str(last.get("status")) in ("failed", "blocked")
      and all(x["status"] in ("failed", "blocked", "pending") for x in rows)
      and any(x["has_missing"] and x["has_action"] for x in rows[1:]))
print(json.dumps({"ok": ok, "retry_hint_runs": stats.get("retry_hint_runs"),
                  "retry_hint_done": stats.get("retry_hint_done"),
                  "retry_hint_rate": stats.get("retry_hint_rate"), "rows": rows},
                 ensure_ascii=False, indent=1))
raise SystemExit(0 if ok else 1)
