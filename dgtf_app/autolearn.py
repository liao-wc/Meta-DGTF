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
    # 去掉 App 入口包装，保留真正任务
    if "来自Meta-DGTF app" in task and "\n\n" in task:
        task = task.rsplit("\n\n", 1)[-1].strip() or task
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


def learn(session_id, events, root=None, state_path=None, log_path=None):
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
        from dgtf_super_agent.src.dgtf_engine_bridge import run_engine_bridge
        report = run_engine_bridge(
            turn["task"],
            {"answer": {"lane": "answer", "status": "done",
                        "output": turn["answer"]}},
            {}, turn["answer"], quality={"score": quality})
        gates = ((report.get("modules") or {}).get("answer_gates") or {})
        blocked = bool(gates.get("block"))
        if blocked:
            quality = 40
    except Exception:
        pass
    remembered = False
    try:
        from dgtf_super_agent.src.global_memory import GlobalMemory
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
           "task": turn["task"][:240], "quality": quality,
           "blocked": blocked, "remembered": remembered,
           "gates": gates, "last_seq": turn["last_seq"]}
    _append_log(row, log_path)
    return {"ok": True, "learned": True, "task": turn["task"][:240],
            "signature": turn["signature"],
            "quality": quality, "blocked": blocked,
            "remembered": remembered, "gates": gates}
