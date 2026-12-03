"""Post-execution critique for missions (structured, reusable)."""
from __future__ import annotations

import json
import time
from pathlib import Path


def _path(root):
    d = Path(root) / "dgtf_memory"
    d.mkdir(parents=True, exist_ok=True)
    return d / "mission_critiques.jsonl"


def build(mission):
    steps = list(mission.get("steps") or [])
    done = [str(s.get("title")) for s in steps if s.get("status") == "done"]
    failed = [str(s.get("title")) for s in steps if s.get("status") == "error"]
    tools = []
    routes = []
    for s in steps:
        detail = str(s.get("detail") or "")
        if "tools=" in detail:
            tools.extend([x for x in detail.split("tools=", 1)[1].split(",") if x])
        if "route=" in detail:
            routes.append(detail.split("route=", 1)[1].split(" ", 1)[0])
    status = str(mission.get("status") or "")
    err = str(mission.get("error") or "")
    if status == "done":
        assessment = "success"
        next_action = "将本次成功路径写入技能库，供相似任务复用"
    elif "verify_missing" in err:
        assessment = "verification_failed"
        next_action = "检查验收条件；优先补全缺失证据，其次调整阶段产出"
    elif "preempted" in err:
        assessment = "preempted"
        next_action = "保留已完成阶段，等待高优先级任务结束后继续"
    elif "owner_dead" in err or "stale" in err:
        assessment = "recovered"
        next_action = "检查 Worker 稳定性；保留阶段进度"
    else:
        assessment = "failed"
        next_action = "缩小任务范围，增加验收证据，或切换执行器"
    return {"id": str(mission.get("id") or ""),
            "at": time.time(), "goal": str(mission.get("goal") or "")[:300],
            "status": status, "attempts": int(mission.get("attempts") or 0),
            "assessment": assessment, "error": err[:400],
            "done_steps": done[:10], "failed_steps": failed[:10],
            "tools": list(dict.fromkeys(tools))[:20],
            "routes": list(dict.fromkeys(routes))[:8],
            "next_action": next_action}


def record(root, mission):
    mid = str((mission or {}).get("id") or "")
    if not mid:
        return
    p = _path(root)
    try:
        if p.is_file() and mid in p.read_text(encoding="utf-8",
                                               errors="replace"):
            return
    except Exception:
        pass
    rec = build(mission)
    with open(p, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec, ensure_ascii=False) + chr(10))
    return rec


def summary(root, limit=20):
    p = _path(root)
    rows = []
    if p.is_file():
        for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                rows.append(json.loads(line))
            except Exception:
                pass
    assessments = {}
    actions = {}
    for r in rows:
        a = str(r.get("assessment") or "unknown")
        assessments[a] = assessments.get(a, 0) + 1
        na = str(r.get("next_action") or "")
        if na:
            actions[na] = actions.get(na, 0) + 1
    lessons = [{"action": k, "n": v} for k, v in
               sorted(actions.items(), key=lambda kv: kv[1], reverse=True)[:5]]
    return {"ok": True, "n": len(rows),
            "assessments": assessments, "lessons": lessons,
            "critiques": rows[-max(1, int(limit or 20)):]}


def hint(root, goal):
    from dgtf_engine.sa.self_learning import category as _cat
    cat = _cat(goal)
    for r in reversed(summary(root, 200).get("critiques") or []):
        if _cat(r.get("goal")) != cat:
            continue
        if str(r.get("assessment")) == "success":
            continue
        return r
    return None


def improvement_goal(root):
    c = None
    for _r in reversed(summary(root, 200).get("critiques") or []):
        if str(_r.get("assessment")) == "success":
            continue
        # 防止自改进任务递归引用自己的失败：只从非“分析失败任务”的
        # 原始失败里生成下一轮改进目标。
        _g = str(_r.get("goal") or "").lstrip()
        if _g.startswith("请分析以下失败任务"):
            continue
        c = _r
        break
    if not c:
        return None
    return ("请分析以下失败任务并给出 3 条可执行改进建议，不要修改代码：\n"
            "失败目标：" + str(c.get("goal") or "")[:800] + "\n"
            "失败评估：" + str(c.get("assessment") or "") + "\n"
            "错误：" + str(c.get("error") or "")[:500] + "\n"
            "已有建议：" + str(c.get("next_action") or "")[:500])
