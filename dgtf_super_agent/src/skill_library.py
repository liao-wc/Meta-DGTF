"""Experience-distilled skill memory for Super Agent."""
from __future__ import annotations

import json
import re
import time
from pathlib import Path

from dgtf_engine.sa.self_learning import category


def _path(root):
    d = Path(root) / "dgtf_memory"
    d.mkdir(parents=True, exist_ok=True)
    return d / "sa_skills.jsonl"


def _tokens(text):
    return set(re.findall(r"[A-Za-z0-9_]+|[一-鿿]{2,}",
                          str(text or "").lower()))


_NOISE = {"claim", "verify", "replan", "sa_eml_hint",
          "sa_eml_apply", "sa_eml_failure_warn",
          "sa_eml_autorollback", "learning_adjust", "preempted",
          "skill_hint"}


_NOISE = {"claim", "verify", "replan", "sa_eml_hint",
          "sa_eml_apply", "sa_eml_failure_warn",
          "sa_eml_autorollback", "learning_adjust", "preempted",
          "skill_hint", "critique_hint", "improvement_hint",
          "route", "auto_improve_queued", "sa_eml_skip"}


def _clean_steps(steps):
    return [str(s) for s in (steps or []) if str(s) not in _NOISE]


def migrate(root):
    rows = _load(root)
    out = {}
    order = []
    for r in rows:
        cat = r.get("category")
        steps = _clean_steps(r.get("steps") or [])
        if not steps:
            continue
        routes = r.get("routes") or []
        sig = _sig(cat, steps, routes)
        if sig in out:
            prev = out[sig]
            prev["n"] = int(prev.get("n") or 1) + int(r.get("n") or 1)
            prev["last_at"] = max(float(prev.get("last_at") or 0),
                                  float(r.get("last_at") or r.get("at") or 0))
            prev["routes"] = sorted(set(
                [str(x) for x in (prev.get("routes") or [])]
                + [str(x) for x in (r.get("routes") or [])]))
        else:
            r["steps"] = steps
            r["n"] = int(r.get("n") or 1)
            r["last_at"] = float(r.get("last_at") or r.get("at") or 0)
            out[sig] = r
            order.append(sig)
    curated = [out[s] for s in order]
    _save(root, curated[-200:])
    try:
        curated = enforce_limit(root)
    except Exception:
        pass
    return curated


MAX_SKILLS = 50


def _retention_score(row):
    n = int(row.get("n") or 1)
    last = float(row.get("last_at") or row.get("at") or 0)
    return n * 2 + last


def enforce_limit(root, max_skills=MAX_SKILLS):
    rows = _load(root)
    if len(rows) <= max_skills:
        return rows
    rows = sorted(rows, key=_retention_score, reverse=True)[:max_skills]
    _save(root, rows)
    return rows


def _sig(category, steps, routes):
    import re as _re
    clean = []
    for s in steps or []:
        s = str(s)
        if s in _NOISE:
            continue
        clean.append(_re.sub(r"\d+", "N", s))
    # Deduplicate repeated steps and merge route variants into one skill.
    uniq = list(dict.fromkeys(clean))
    return str(category) + "|" + "|".join(uniq)


def _load(root):
    p = _path(root)
    rows = []
    if p.is_file():
        for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                rows.append(json.loads(line))
            except Exception:
                pass
    return rows


def _save(root, rows):
    p = _path(root)
    tmp = p.with_suffix(".tmp")
    tmp.write_text("".join(json.dumps(x, ensure_ascii=False) + chr(10)
                           for x in rows), encoding="utf-8")
    tmp.replace(p)


def record(root, mission):
    if not mission or mission.get("status") != "done":
        return
    mid = str(mission.get("id") or "")
    if not mid:
        return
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
    cat = category(mission.get("goal"))
    sig = _sig(cat, steps, routes)
    rows = _load(root)
    # curate existing duplicates + update matching signature
    curated = []
    seen = {}
    for r in rows:
        rs = _sig(r.get("category"), r.get("steps") or [], r.get("routes") or [])
        if rs in seen:
            prev = seen[rs]
            prev["n"] = int(prev.get("n") or 1) + int(r.get("n") or 1)
            prev["last_at"] = max(float(prev.get("last_at") or 0),
                                  float(r.get("at") or 0))
            continue
        r["n"] = int(r.get("n") or 1)
        r["last_at"] = max(float(r.get("at") or 0), float(r.get("last_at") or 0))
        seen[rs] = r
        curated.append(r)
    if sig in seen:
        hit = seen[sig]
        hit["n"] = int(hit.get("n") or 1) + 1
        hit["last_at"] = time.time()
    else:
        curated.append({"id": mid, "at": time.time(), "last_at": time.time(),
                        "n": 1, "category": cat,
                        "goal": str(mission.get("goal") or "")[:300],
                        "steps": steps[:10],
                        "tools": list(dict.fromkeys(tools))[:20],
                        "routes": list(dict.fromkeys(routes))[:8]})
    _save(root, curated[-200:])


def retrieve(root, goal, limit=3):
    try:
        migrate(root)
    except Exception:
        pass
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
    try:
        migrate(root)
    except Exception:
        pass
    p = _path(root)
    rows = []
    if p.is_file():
        for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                rows.append(json.loads(line))
            except Exception:
                pass
    return {"ok": True, "n": len(rows), "capacity": MAX_SKILLS,
            "skills": rows[-limit:]}
