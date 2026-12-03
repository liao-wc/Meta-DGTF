# -*- coding: utf-8 -*-
"""DSH 完成轮次的自学习：提取问答、验证、写入长期记忆。"""
from __future__ import annotations

import hashlib
import json
import re
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
STATE_PATH = PROJECT_ROOT / "dgtf_memory" / "governance" / "autolearn_state.json"
LOG_PATH = PROJECT_ROOT / "dgtf_memory" / "governance" / "learning_log.jsonl"


def _text(ev):
    return str((ev or {}).get("text") or "").strip()


def extract_completed_turn(events):
    """取最后一个已结束轮次：user 任务 + 最后 assistant 文本。"""
    conv = sorted(list(events or []),
                  key=lambda e: (int(e.get("seq") or 0), int(e.get("idx") or 0)))
    turn_start = -1
    last = None
    for i, ev in enumerate(conv):
        if ev.get("type") == "status":
            phase = str(ev.get("phase") or "")
            if phase == "turn_start":
                turn_start = i
            elif phase == "turn_end" and turn_start >= 0:
                last = (turn_start, i)
    if not last:
        return None
    rows = conv[last[0] + 1:last[1]]
    task = ""
    answer = ""
    for ev in rows:
        if ev.get("type") == "user" and not task:
            task = _text(ev)
        elif ev.get("type") == "text" and _text(ev):
            answer = _text(ev)
    if not task or not answer:
        return None
    if "<goal_round>" in task or "goal_round" in task[:80]:
        return None
    # 去掉治理层/App 入口包装，保留真正任务；最多迭代清理几层嵌套。
    for _ in range(5):
        _before = task
        if "原任务：\n" in task:
            task = task.rsplit("原任务：\n", 1)[-1].split("\n\n上一轮答案", 1)[0]
        if "任务：\n" in task:
            task = task.rsplit("任务：\n", 1)[-1]
        elif "\n\n任务：" in task:
            task = task.rsplit("\n\n任务：", 1)[-1]
        elif "来自Meta-DGTF app" in task and "\n\n" in task:
            task = task.rsplit("\n\n", 1)[-1]
        for _prefix in ("来自 Super Agent（由 DSH 接管）：",
                        "来自 Super Agent 委派任务：",
                        "来自 Super Agent（由 DSH 接管）： "):
            if task.startswith(_prefix):
                task = task[len(_prefix):]
        task = task.strip()
        if task == _before:
            break
    if not task:
        return None
    sig = hashlib.sha256((task + "\n---\n" + answer).encode(
        "utf-8", "replace")).hexdigest()[:24]
    return {"task": task[:1000], "answer": answer[:4000],
            "signature": sig, "last_seq": int(rows[-1].get("seq") or 0) if rows else 0}



def build_retry_prompt(turn, gates=None):
    turn = turn or {}
    gates = gates or {}
    return (
        "【Super Agent 自我迭代】上一轮答案未通过 DGTF 门控验证。\n"
        "请针对同一任务重做，不要改题、不要解释流程，只给出修正后的最终答案。\n"
        "门控信息：block=%s keys=%s\n\n原任务：\n%s\n\n上一轮答案：\n%s\n" % (
            bool(gates.get("block")),
            ",".join(gates.get("keys") or []),
            str(turn.get("task") or "")[:1500],
            str(turn.get("answer") or "")[:2500]))


def claim_retry(session_id, task, state_path=None, limit=1):
    """同一任务最多自动重试一次；返回是否允许本次重试。"""
    import hashlib as _hash
    key = _hash.sha256(str(task or "").encode("utf-8", "replace")).hexdigest()[:24]
    st = _load_state(state_path)
    sid = str(session_id or "")
    rec = st.get("_retry") or {}
    by_task = rec.get(sid) or {}
    used = int(by_task.get(key) or 0)
    if used >= int(limit or 1):
        return False
    by_task[key] = used + 1
    rec[sid] = by_task
    st["_retry"] = rec
    _save_state(st, state_path)
    return True


def _load_state(path=None):
    try:
        p = Path(path or STATE_PATH)
        d = json.loads(p.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def _save_state(state, path=None):
    try:
        p = Path(path or STATE_PATH)
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(p.suffix + ".tmp")
        tmp.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
        tmp.replace(p)
    except Exception:
        pass


def _append_log(row, path=None):
    try:
        p = Path(path or LOG_PATH)
        p.parent.mkdir(parents=True, exist_ok=True)
        with p.open("a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    except Exception:
        pass



def recent_learning(limit=50, session_id="", path=None):
    limit = max(1, min(500, int(limit or 50)))
    rows = []
    try:
        p = Path(path or LOG_PATH)
        if not p.is_file():
            return []
        for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                row = json.loads(line)
            except Exception:
                continue
            if not isinstance(row, dict):
                continue
            if session_id and str(row.get("session_id") or "") != str(session_id):
                continue
            rows.append(row)
    except Exception:
        return []
    return rows[-limit:][::-1]


def learning_stats(session_id="", path=None):
    rows = recent_learning(limit=500, session_id=session_id, path=path)
    total = len(rows)
    blocked = sum(1 for r in rows if r.get("blocked"))
    remembered = sum(1 for r in rows if r.get("remembered"))
    qualities = [float(r.get("quality") or 0) for r in rows]
    return {
        "total": total,
        "blocked": blocked,
        "remembered": remembered,
        "avg_quality": round(sum(qualities) / total, 1) if total else 0.0,
        "last_ts": int(rows[0].get("ts") or 0) if rows else 0,
    }




def _answer_preview(text, limit=300):
    s = re.sub(r"(?i)(bearer\s+)[A-Za-z0-9._\-]+", r"\1***", str(text or ""))
    s = re.sub(r"sk-[A-Za-z0-9]{8,}", "sk-***", s)
    s = re.sub(r"(?i)(api[_-]?key|token|secret|password)\s*[:=]\s*\S+",
               r"\1=***", s)
    return re.sub(r"\s+", " ", s).strip()[:limit]


def sample_learning(limit=5, session_id="", path=None):
    rows = recent_learning(limit=200, session_id=session_id, path=path)
    return rows[:max(1, min(20, int(limit or 5)))]



def mark_retry_queued(session_id, task, path=None):
    """把最近一条同 session+task 的学习记录标记为已自动重试。"""
    p = Path(path or LOG_PATH)
    try:
        lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
    except Exception:
        return False
    rows = []
    for line in lines:
        try:
            row = json.loads(line)
        except Exception:
            continue
        if isinstance(row, dict):
            rows.append(row)
    target = "%s:%s" % (str(session_id or ""), str(task or "")[:240])
    marked = False
    for row in reversed(rows):
        key = "%s:%s" % (str(row.get("session_id") or ""),
                         str(row.get("task") or "")[:240])
        if key == target:
            row["retry_queued"] = True
            row["retry_ts"] = int(time.time())
            marked = True
            break
    if not marked:
        return False
    try:
        tmp = p.with_suffix(p.suffix + ".tmp")
        tmp.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows)
                       + ("\n" if rows else ""), encoding="utf-8")
        tmp.replace(p)
    except Exception:
        return False
    return True



def trend(days=7, path=None):
    """按自然日聚合最近学习记录。"""
    import datetime as _dt
    n = max(1, min(30, int(days or 7)))
    rows = recent_learning(limit=1000, path=path)
    buckets = {}
    today = _dt.date.today()
    for off in range(n):
        key = (today - _dt.timedelta(days=off)).isoformat()
        buckets[key] = {"date": key, "total": 0, "blocked": 0,
                        "remembered": 0, "quality_sum": 0.0}
    for r in rows:
        try:
            key = _dt.datetime.fromtimestamp(
                float(r.get("ts") or 0)).date().isoformat()
        except Exception:
            continue
        if key not in buckets:
            continue
        b = buckets[key]
        b["total"] += 1
        b["blocked"] += 1 if r.get("blocked") else 0
        b["remembered"] += 1 if r.get("remembered") else 0
        b["quality_sum"] += float(r.get("quality") or 0)
    out = []
    for key in sorted(buckets):
        b = buckets[key]
        b["avg_quality"] = round(b.pop("quality_sum") / b["total"], 1) if b["total"] else 0.0
        out.append(b)
    return out



def audit(path=None):
    """学习记录一致性审计：质量分与门控结果不应矛盾。"""
    rows = recent_learning(limit=1000, path=path)
    issues = []
    for r in rows:
        q = float(r.get("quality") or 0)
        blocked = bool(r.get("blocked"))
        verdict = str(r.get("gates_verdict") or "")
        reason = ""
        if blocked and q >= 80:
            reason = "blocked 但质量分过高"
        elif (not blocked) and q < 80:
            reason = "未 blocked 但质量分过低"
        elif verdict == "blocked" and not blocked:
            reason = "verdict 与 blocked 标记不一致"
        if reason:
            issues.append({"task": str(r.get("task") or "")[:180],
                           "quality": q, "blocked": blocked,
                           "verdict": verdict, "reason": reason})
    return {"total": len(rows), "issue_count": len(issues),
            "issues": issues[:20]}


def search_learning(query, limit=100, session_id="", path=None):
    q = str(query or "").strip().lower()
    rows = recent_learning(limit=500, session_id=session_id, path=path)
    if q:
        rows = [r for r in rows if q in str(r.get("task") or "").lower()]
    return rows[:max(1, min(200, int(limit or 100)))]


def evaluation(path=None, state_path=None):
    rows = recent_learning(limit=500, path=path)
    total = len(rows)
    blocked = sum(1 for r in rows if r.get("blocked"))
    remembered = sum(1 for r in rows if r.get("remembered"))
    qualities = [float(r.get("quality") or 0) for r in rows]
    retries = 0
    try:
        st = _load_state(state_path)
        for by_task in (st.get("_retry") or {}).values():
            retries += sum(int(v or 0) for v in (by_task or {}).values())
    except Exception:
        pass
    return {
        "total": total,
        "blocked": blocked,
        "remembered": remembered,
        "retries": retries,
        "avg_quality": round(sum(qualities) / total, 1) if total else 0.0,
        "blocked_rate": round(blocked / total, 4) if total else 0.0,
        "remember_rate": round(remembered / total, 4) if total else 0.0,
    }


def maintain(log_path=None, state_path=None, max_entries=500, max_age_days=90):
    """清理旧学习记录：去重、按时间裁剪、清理过期 state。"""
    p = Path(log_path or LOG_PATH)
    rows = []
    try:
        if p.is_file():
            for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
                try:
                    row = json.loads(line)
                except Exception:
                    continue
                if isinstance(row, dict):
                    rows.append(row)
    except Exception:
        rows = []
    cutoff = time.time() - max(1, int(max_age_days)) * 86400
    kept = {}
    for r in rows:
        try:
            ts = float(r.get("ts") or 0)
        except Exception:
            ts = 0
        if ts and ts < cutoff:
            continue
        key = (str(r.get("session_id") or ""), str(r.get("task") or ""))
        kept[key] = r
    trimmed = sorted(kept.values(), key=lambda x: float(x.get("ts") or 0))
    if len(trimmed) > int(max_entries):
        trimmed = trimmed[-int(max_entries):]
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(p.suffix + ".tmp")
        tmp.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in trimmed)
                       + ("\n" if trimmed else ""), encoding="utf-8")
        tmp.replace(p)
    except Exception:
        pass
    removed_state = 0
    try:
        st = _load_state(state_path)
        for sid in list(st.keys()):
            if sid == "_retry":
                continue
            rec = st.get(sid) or {}
            if float(rec.get("ts") or 0) and float(rec.get("ts") or 0) < cutoff:
                st.pop(sid, None)
                removed_state += 1
        _save_state(st, state_path)
    except Exception:
        pass
    return {"before": len(rows), "after": len(trimmed),
            "removed": max(0, len(rows) - len(trimmed)),
            "removed_state": removed_state}


def learn(session_id, events, root=None, state_path=None, log_path=None,
          persist=True):
    turn = extract_completed_turn(events)
    if not turn:
        return {"ok": True, "learned": False, "reason": "no_completed_turn"}
    sid = str(session_id or "")
    st = _load_state(state_path)
    prev = (st.get(sid) or {}).get("signature")
    if prev == turn["signature"]:
        return {"ok": True, "learned": False, "reason": "duplicate",
                "task": turn["task"][:200]}
    quality = 80
    blocked = False
    gates = {}
    try:
        _ans = str(turn.get("answer") or "").strip()
        blocked = ((not _ans) or _ans.startswith(("{", "["))
                   or len(_ans) < 20)
        gates = {"block": bool(blocked),
                 "reason": ("empty_or_suspicious" if blocked else "ok")}
        if blocked:
            quality = 40
    except Exception:
        pass
    remembered = False
    if not persist:
        return {"ok": True, "learned": True, "task": turn["task"][:240],
                "signature": turn["signature"], "quality": quality,
                "blocked": blocked, "remembered": False, "gates": gates,
                "dry_run": True}
    try:
        from dgtf_engine.sa.global_memory import GlobalMemory
        remembered = bool(GlobalMemory(root or PROJECT_ROOT).remember(
            turn["task"], turn["answer"], channel="content",
            context="DSH 完成轮次自动学习；DGTF answer_gates block=%s" % blocked,
            self_note="governed-dsh-autolearn", quality=quality,
            route="dsh-governed"))
    except Exception:
        remembered = False
    st[sid] = {"signature": turn["signature"], "ts": int(time.time()),
               "task": turn["task"][:300], "quality": quality,
               "blocked": blocked, "remembered": remembered}
    _save_state(st, state_path)
    row = {"ts": int(time.time()), "session_id": sid,
           "task": turn["task"][:240], "answer_preview": _answer_preview(turn["answer"]),
           "quality": quality, "blocked": blocked, "remembered": remembered,
           "retry_queued": False,
           "gates_verdict": str((gates or {}).get("verdict") or ""),
           "gates": gates, "last_seq": turn["last_seq"]}
    _append_log(row, log_path)
    return {"ok": True, "learned": True, "task": turn["task"][:240],
            "signature": turn["signature"],
            "quality": quality, "blocked": blocked,
            "remembered": remembered, "gates": gates}
