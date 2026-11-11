"""Experience-distilled skill memory for Super Agent."""
from __future__ import annotations

import json
import re
import time
from pathlib import Path

from .self_learning import category


def _path(root):
    d = Path(root) / "dgtf_memory"
    d.mkdir(parents=True, exist_ok=True)
    return d / "sa_skills.jsonl"


def _tokens(text):
    return set(re.findall(r"[A-Za-z0-9_]+|[一-鿿]{2,}",
                          str(text or "").lower()))


def record(root, mission):
    if not mission or mission.get("status") != "done":
        return
    mid = str(mission.get("id") or "")
    if not mid:
        return
    p = _path(root)
    try:
        if p.is_file() and mid in p.read_text(encoding="utf-8",
                                                errors="replace"):
            return
    except Exception:
        pass
    steps = [str(s.get("title") or "") for s in (mission.get("steps") or [])
             if s.get("title") not in ("claim", "verify", "replan",
                                       "sa_eml_hint", "sa_eml_apply",
                                       "sa_eml_failure_warn",
                                       "sa_eml_autorollback",
                                       "learning_adjust", "preempted",
                                       "skill_hint")]
    tools = []
    routes = []
    for s in mission.get("steps") or []:
        detail = str(s.get("detail") or "")
        if "tools=" in detail:
            tools.extend([x for x in detail.split("tools=", 1)[1].split(",") if x])
        if "route=" in detail:
            routes.append(detail.split("route=", 1)[1].split(" ", 1)[0])
    rec = {"id": mid, "at": time.time(),
           "category": category(mission.get("goal")),
           "goal": str(mission.get("goal") or "")[:300],
           "steps": steps[:10], "tools": list(dict.fromkeys(tools))[:20],
           "routes": list(dict.fromkeys(routes))[:8]}
    with open(p, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec, ensure_ascii=False) + chr(10))


def retrieve(root, goal, limit=3):
    p = _path(root)
    if not p.is_file():
        return []
    cat = category(goal)
    toks = _tokens(goal)
    rows = []
    for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            r = json.loads(line)
        except Exception:
            continue
        score = 0
        if r.get("category") == cat:
            score += 4
        score += len(toks & _tokens(r.get("goal")))
        score += len(toks & _tokens(" ".join(r.get("steps") or []))) * 0.5
        if score > 0:
            rows.append((score, r))
    rows.sort(key=lambda x: (-x[0], -float(x[1].get("at") or 0)))
    return [r for _, r in rows[:max(1, int(limit or 3))]]


def summary(root, limit=20):
    p = _path(root)
    rows = []
    if p.is_file():
        for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                rows.append(json.loads(line))
            except Exception:
                pass
    return {"ok": True, "n": len(rows), "skills": rows[-limit:]}
