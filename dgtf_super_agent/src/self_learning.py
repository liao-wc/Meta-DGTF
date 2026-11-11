"""Mission outcome learning and self-iteration hints."""
from __future__ import annotations

import json
import time
from pathlib import Path


def _path(root):
    d = Path(root) / "dgtf_memory"
    d.mkdir(parents=True, exist_ok=True)
    return d / "self_learning.json"


def category(goal):
    low = str(goal or "").lower()
    if any(k in low for k in ("浏览", "网页", "http", "https", "打开")):
        return "browser"
    if any(k in low for k in ("git", "分支", "提交")):
        return "git"
    if any(k in low for k in ("dgtf", "生产引擎", "引擎")):
        return "dgtf"
    if any(k in low for k in ("dsh", "对话", "会话")):
        return "dsh"
    if any(k in low for k in ("计算", "等于", "+", "-", "*", "/")):
        return "arithmetic"
    if any(k in low for k in ("文件", "读取", "写入", "搜索", "readme")):
        return "file"
    return "general"


def load(root):
    p = _path(root)
    if not p.is_file():
        return {"version": 1, "runs": [], "categories": {}, "updated": 0}
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
        d.setdefault("runs", [])
        d.setdefault("categories", {})
        return d
    except Exception:
        return {"version": 1, "runs": [], "categories": {}, "updated": 0}


def _save(root, data):
    p = _path(root)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    tmp.replace(p)


def record(root, mission):
    if not mission:
        return
    mid = str(mission.get("id") or "")
    if not mid:
        return
    data = load(root)
    if any(str(x.get("id")) == mid for x in data.get("runs") or []):
        return
    cat = category(mission.get("goal"))
    status = str(mission.get("status") or "")
    attempts = int(mission.get("attempts") or 0)
    routes = []
    for s in mission.get("steps") or []:
        detail = str(s.get("detail") or "")
        if "route=" in detail:
            routes.append(detail.split("route=", 1)[1].split(" ", 1)[0])
    rec = {"id": mid, "goal": str(mission.get("goal") or "")[:300],
           "category": cat, "status": status, "attempts": attempts,
           "error": str(mission.get("error") or "")[:300],
           "routes": routes[:8], "at": time.time()}
    data["runs"].append(rec)
    data["runs"] = data["runs"][-500:]
    bucket = data["categories"].setdefault(
        cat, {"n": 0, "done": 0, "failed": 0, "attempts": 0})
    bucket["n"] += 1
    bucket["attempts"] += attempts
    if status == "done":
        bucket["done"] += 1
    elif status == "failed":
        bucket["failed"] += 1
    data["updated"] = time.time()
    _save(root, data)


def summary(root):
    data = load(root)
    cats = {}
    for name, b in (data.get("categories") or {}).items():
        n = int(b.get("n") or 0)
        done = int(b.get("done") or 0)
        cats[name] = {
            "n": n, "done": done, "failed": int(b.get("failed") or 0),
            "success_rate": round(done / max(1, n), 3),
            "avg_attempts": round(float(b.get("attempts") or 0) / max(1, n), 2),
        }
    hints = []
    for name, c in sorted(cats.items(), key=lambda kv: kv[1]["n"],
                          reverse=True):
        if c["n"] < 2:
            continue
        if c["success_rate"] < 0.6:
            hints.append("category=%s success=%.0f%%：建议增加验收/重试上限"
                         % (name, c["success_rate"] * 100))
        elif c["avg_attempts"] > 1.8:
            hints.append("category=%s avg_attempts=%.1f：建议优化阶段拆分"
                         % (name, c["avg_attempts"]))
    errs = {}
    for r in (data.get("runs") or [])[-200:]:
        if str(r.get("status")) != "failed":
            continue
        err = str(r.get("error") or "unknown")
        key = err.split(":", 1)[0][:80]
        errs[key] = errs.get(key, 0) + 1
    proposals = []
    for key, n in sorted(errs.items(), key=lambda kv: kv[1], reverse=True)[:5]:
        if n >= 2:
            proposals.append(
                "重复失败模式 %s（%d 次）：建议增加验收/重试，或检查执行器"
                % (key, n))
    return {"ok": True, "updated": data.get("updated") or 0,
            "categories": cats, "runs": (data.get("runs") or [])[-20:],
            "hints": hints[-8:], "proposals": proposals[-8:]}
