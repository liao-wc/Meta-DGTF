"""Super Agent shadow EML: learn task-orchestration priors, record only."""
from __future__ import annotations

import json
import time
from pathlib import Path

from dgtf_engine.sa.self_learning import category


def _path(root):
    d = Path(root) / "dgtf_memory"
    d.mkdir(parents=True, exist_ok=True)
    return d / "sa_eml.jsonl"


def mode_path(root):
    return Path(root) / "dgtf_memory" / "sa_eml_mode.json"


def get_mode(root):
    try:
        import json as _json
        d = _json.loads(mode_path(root).read_text(encoding="utf-8"))
        m = str(d.get("mode") or "shadow")
        return m if m in ("shadow", "active") else "shadow"
    except Exception:
        return "shadow"


def set_mode(root, mode, manual=False):
    import json as _json
    m = "active" if str(mode) == "active" else "shadow"
    p = mode_path(root)
    p.parent.mkdir(parents=True, exist_ok=True)
    _now = time.time()
    _rec = {"mode": m, "failures": 0, "updated": _now,
            "active_since": _now if m == "active" else 0}
    if manual:
        # 人工回退 shadow 后给 30 分钟观察期，期间 auto_mode 不再自动提升。
        _rec["manual_until"] = _now + 1800 if m == "shadow" else 0
    p.write_text(_json.dumps(_rec,
                             ensure_ascii=False, indent=1), encoding="utf-8")
    return m


def get_policy(root):
    import json as _json
    d = {"mode": "shadow", "categories": [], "routes":
         ["agent_loop", "advanced", "production"]}
    try:
        raw = _json.loads(mode_path(root).read_text(encoding="utf-8"))
        d["mode"] = str(raw.get("mode") or "shadow")
        d["categories"] = [str(x) for x in (raw.get("categories") or [])]
        d["routes"] = [str(x) for x in
                       (raw.get("routes") or d["routes"])]
    except Exception:
        pass
    return d


def set_policy(root, categories=None, routes=None):
    import json as _json
    p = mode_path(root)
    try:
        d = _json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        d = {"mode": "shadow"}
    d["categories"] = [str(x) for x in (categories or [])]
    d["routes"] = [str(x) for x in (routes or [])]
    d["updated"] = time.time()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(_json.dumps(d, ensure_ascii=False, indent=1),
                 encoding="utf-8")
    return get_policy(root)


def should_apply(root, category, route):
    p = get_policy(root)
    if p.get("mode") != "active":
        return False
    if str(route) not in (p.get("routes") or []):
        return False
    cats = p.get("categories") or []
    if cats and str(category) not in cats:
        return False
    return True


def record_active_failure(root, threshold=2):
    import json as _json
    p = mode_path(root)
    try:
        d = _json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        d = {"mode": "shadow"}
    if str(d.get("mode")) != "active":
        return {"count": 0, "rolled_back": False}
    n = int(d.get("failures") or 0) + 1
    rolled = n >= max(1, int(threshold or 2))
    d["failures"] = 0 if rolled else n
    d["mode"] = "shadow" if rolled else "active"
    d["updated"] = time.time()
    p.write_text(_json.dumps(d, ensure_ascii=False, indent=1),
                 encoding="utf-8")
    return {"count": n, "rolled_back": rolled}


def reset_active_failures(root):
    import json as _json
    p = mode_path(root)
    try:
        d = _json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return
    if d.get("failures"):
        d["failures"] = 0
        d["updated"] = time.time()
        p.write_text(_json.dumps(d, ensure_ascii=False, indent=1),
                     encoding="utf-8")


def _is_synthetic(row):
    if not row:
        return False
    if row.get("synthetic"):
        return True
    rid = str(row.get("id") or "")
    return rid.startswith("synthetic-") or str(row.get("goal") or "") == "合成样本"


def observe(root, mission):
    if not mission:
        return
    mid = str(mission.get("id") or "")
    if not mid:
        return
    p = _path(root)
    try:
        for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
            if mid in line:
                return
    except Exception:
        pass
    routes = []
    tools = []
    for s in mission.get("steps") or []:
        detail = str(s.get("detail") or "")
        if "route=" in detail:
            routes.append(detail.split("route=", 1)[1].split(" ", 1)[0])
        if "tools=" in detail:
            tools.extend([x for x in detail.split("tools=", 1)[1].split(",") if x])
    rec = {"id": mid, "at": time.time(),
           "category": category(mission.get("goal")),
           "goal": str(mission.get("goal") or "")[:300],
           "status": str(mission.get("status") or ""),
           "attempts": int(mission.get("attempts") or 0),
           "routes": routes[:8], "tools": list(dict.fromkeys(tools))[:20],
           "synthetic": bool(mission.get("synthetic")
                              or str(mid).startswith("synthetic-")
                              or str(mission.get("goal") or "") == "合成样本"),
           "recommended_route": str(mission.get("sa_eml_recommended") or ""),
           "sa_eml_mode": str(mission.get("sa_eml_mode") or "shadow"),
           "error": str(mission.get("error") or "")[:200]}
    try:
        with open(p, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec, ensure_ascii=False) + chr(10))
    except Exception:
        pass


def summary(root):
    p = _path(root)
    rows = []
    if p.is_file():
        for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                rows.append(json.loads(line))
            except Exception:
                pass
    rows = rows[-500:]
    cats = {}
    route_stats = {}
    real_n = synthetic_n = 0
    for r in rows:
        if _is_synthetic(r):
            synthetic_n += 1
            continue
        real_n += 1
        cat = str(r.get("category") or "general")
        b = cats.setdefault(cat, {"n": 0, "done": 0, "failed": 0,
                                  "attempts": 0})
        b["n"] += 1
        b["attempts"] += int(r.get("attempts") or 0)
        if r.get("status") == "done":
            b["done"] += 1
        elif r.get("status") == "failed":
            b["failed"] += 1
        for route in (r.get("routes") or ["unknown"]):
            _base = str(route).split("/", 1)[0]
            if _base in ("0", "1", "both", "all", "unknown"):
                continue
            key = cat + "|" + _base
            rb = route_stats.setdefault(key, {"category": cat, "route": _base,
                                              "n": 0, "done": 0})
            rb["n"] += 1
            if r.get("status") == "done":
                rb["done"] += 1
    for b in cats.values():
        b["success_rate"] = round(b["done"] / max(1, b["n"]), 3)
        b["avg_attempts"] = round(b["attempts"] / max(1, b["n"]), 2)
    recs = []
    for key, rb in route_stats.items():
        if rb["n"] < 3:
            continue
        rate = rb["done"] / max(1, rb["n"])
        if rate >= 0.6:
            recs.append({"category": rb["category"], "route": rb["route"],
                         "n": rb["n"], "success_rate": round(rate, 3),
                         "status": "shadow",
                         "suggestion": "可优先尝试路由 " + rb["route"]})
    promo = []
    for x in recs:
        if x["n"] >= 3 and x["success_rate"] >= 0.6:
            promo.append(dict(x, status="promotion_ready"))
    try:
        from dgtf_super_agent.src.eml_bridge import status as _eml_status
        _d = _eml_status(root)
        _hints = []
        for a in (_d.get("active_actions") or []):
            act = a.get("action") or {}
            key = str(act.get("key") or "")
            if key in ("rounds_delta", "note_cost_no_gain", "prefer_layer"):
                _hints.append({"id": a.get("id"), "key": key,
                               "action": act,
                               "why": str(a.get("why") or "")[:160]})
        _dg = {"total": _d.get("total"), "active": _d.get("active"),
               "shadow": _d.get("shadow"), "hints": _hints[-8:]}
    except Exception as exc:
        _dg = {"ok": False, "error": str(exc), "hints": []}
    agree_n = agree_hit = shadow_obs = 0
    _active_rows = []
    try:
        _mode_raw = json.loads(mode_path(root).read_text(encoding="utf-8"))
        _active_since = float(_mode_raw.get("active_since") or 0)
    except Exception:
        _active_since = 0
    for r in rows:
        rr = r.get("recommended_route")
        if not rr or str(rr) in ("0", "1", "both", "all"):
            continue
        if str(r.get("sa_eml_mode")) != "active":
            shadow_obs += 1
            continue
        if _active_since and float(r.get("at") or 0) < _active_since:
            continue
        if not (r.get("routes") or []):
            continue
        agree_n += 1
        _segs = set()
        for _route in (r.get("routes") or []):
            _segs.update(str(_route).split("/"))
        _ok = str(rr) in _segs
        if _ok:
            agree_hit += 1
        _active_rows.append(_ok)
    _recent = _active_rows[-10:]
    _recent_hit = sum(1 for x in _recent if x)
    return {"ok": True, "n": len(rows), "real_n": real_n,
            "synthetic_n": synthetic_n, "categories": cats,
            "shadow_recommendations": recs[-10:],
            "promotion_candidates": promo[-10:],
            "dgtf_experience": _dg,
            "agreement": {"n": agree_n, "hit": agree_hit,
                          "rate": round(agree_hit / max(1, agree_n), 3),
                          "recent_n": len(_recent),
                          "recent_hit": _recent_hit,
                          "recent_rate": round(_recent_hit / max(1, len(_recent)), 3),
                          "shadow_observations": shadow_obs},
            "mode": get_mode(root), "updated": rows[-1]["at"] if rows else 0}


def auto_mode(root):
    """Conservative automatic promotion/demotion of active routing."""
    import json as _j
    mode = get_mode(root)
    if mode == "active":
        try:
            d = _j.loads(mode_path(root).read_text(encoding="utf-8"))
            if int(d.get("failures") or 0) >= 2:
                set_mode(root, "shadow")
                return "shadow"
        except Exception:
            pass
        return mode
    try:
        d = _j.loads(mode_path(root).read_text(encoding="utf-8"))
        if float(d.get("manual_until") or 0) > time.time():
            return mode
    except Exception:
        pass
    try:
        s = summary(root)
        a = s.get("agreement") or {}
        n = int(a.get("n") or 0)
        rn = int(a.get("recent_n") or 0)
        rr = float(a.get("recent_rate") or 0)
        rate = float(a.get("rate") or 0)
        if n >= 20 and rn >= 10 and rr >= 0.8 and rate >= 0.7:
            set_mode(root, "active")
            return "active"
    except Exception:
        pass
    return mode


def recommend(root, goal):
    from dgtf_engine.sa.self_learning import category as _cat
    cat = _cat(goal)
    if cat == "general":
        # general 任务路由差异大（普通任务 state，改进任务 forced answer），
        # 不做 active 推荐，避免把固定路由的改进任务算成不一致。
        return {"ok": True, "category": cat,
                "recommendation": None, "mode": get_mode(root)}
    d = summary(root)
    best = None
    _preferred = {"arithmetic": "state", "dsh": "state",
                  "file": "state", "browser": "advanced"}.get(cat)
    for x in d.get("shadow_recommendations") or []:
        if x.get("category") != cat:
            continue
        if _preferred and str(x.get("route") or "") != _preferred:
            continue
        if best is None or x.get("success_rate", 0) > best.get("success_rate", 0):
            best = x
    if best is None and _preferred:
        best = {"category": cat, "route": _preferred, "n": 0,
                "success_rate": 0.0, "status": "category_prior",
                "suggestion": "类别先验路由 " + _preferred}
    return {"ok": True, "category": cat, "recommendation": best,
            "mode": "shadow"}
