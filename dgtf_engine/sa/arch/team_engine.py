# -*- coding: utf-8 -*-
"""Team execution helpers extracted from old closed_loop/orchestration.

- durable DSH queue (pending/priority/recover/complete)
- multi-child unify (exact replies preserved; deterministic fallback)
- parallel-child plan policy
"""
from __future__ import annotations

import json
import os
import secrets
import time
from pathlib import Path

QUEUE_REL = Path("dgtf_memory") / "closed_loop" / "dsh_queue.json"
EVIDENCE_REL = Path("dgtf_memory") / "closed_loop"
POLICY = {
    "mode": "parallel",
    "max_children": 3,
    "child_timeout_s": 120,
    "max_retries": 2,
    "restore_main": True,
    "executor": "dsh-multi-child-session",
}


def queue_path(root=None) -> Path:
    return Path(root or ".") / QUEUE_REL


def _read(root) -> list:
    p = queue_path(root)
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except Exception:
        return []


def _write(root, rows) -> bool:
    p = queue_path(root)
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(".tmp")
        tmp.write_text(json.dumps(list(rows), ensure_ascii=False, indent=1),
                       encoding="utf-8")
        os.replace(tmp, p)
        return True
    except Exception:
        return False


def enqueue(root, task: str, sessions=None, priority: int = 0) -> dict:
    rows = _read(root)
    req = {"id": "dshq-" + secrets.token_hex(6),
           "task": str(task or "").strip(), "status": "pending",
           "created": time.time(), "priority": int(priority or 0),
           "sessions": list(sessions or ["all"]), "attempts": 0,
           "started_at": 0.0, "finished_at": 0.0, "answer": "",
           "error": ""}
    rows.append(req)
    _write(root, rows)
    return req


def pending(root) -> list:
    rows = [r for r in _read(root) if str(r.get("status")) == "pending"]
    return sorted(rows, key=lambda r: (-int(r.get("priority") or 0),
                                       float(r.get("created") or 0)))


def recover_stale(root, max_age_s: float = 300.0, now: float = None) -> dict:
    now = float(now or time.time())
    rows = _read(root)
    fixed = 0
    for r in rows:
        if str(r.get("status")) != "running":
            continue
        started = float(r.get("started_at") or r.get("created") or 0)
        if started and now - started > float(max_age_s):
            r["status"] = "pending"
            r["error"] = "stale_recovered"
            r["attempts"] = int(r.get("attempts") or 0) + 1
            fixed += 1
    if fixed:
        _write(root, rows)
    return {"ok": True, "recovered": fixed, "rows": len(rows)}


def complete(root, req_id: str, status: str = "done", answer: str = "",
             error: str = "") -> dict:
    rows = _read(root)
    hit = None
    for r in rows:
        if str(r.get("id")) == str(req_id):
            r.update({"status": str(status or "done"),
                      "answer": str(answer or ""),
                      "error": str(error or "")[:500],
                      "finished_at": time.time()})
            hit = dict(r)
            break
    if hit is not None:
        _write(root, rows)
    return {"ok": hit is not None, "row": hit or {}}


def stats(root) -> dict:
    rows = _read(root)
    by = {}
    for r in rows:
        st = str(r.get("status") or "?")
        by[st] = by.get(st, 0) + 1
    return {"total": len(rows), "by_status": by,
            "pending": by.get("pending", 0),
            "running": by.get("running", 0),
            "path": str(queue_path(root))}


def unify(task: str, results) -> dict:
    """Deterministic multi-child unify; exact identical replies preserved."""
    rows = []
    for r in (results or []):
        answer = str((r or {}).get("answer") or "").strip()
        if answer:
            rows.append({"session": str((r or {}).get("session_name") or ""),
                         "session_id": str((r or {}).get("session_id") or ""),
                         "answer": answer})
    best = max(rows, key=lambda x: len(x["answer"]))["answer"] if rows else ""
    sources = [r["session"] for r in rows if r["session"]]
    answers = [r["answer"] for r in rows]
    governance = {"mode": "local-super-agent-unified-output",
                  "backend": "dgtf_super_agent", "source_count": len(rows)}
    if not rows:
        unified = "Super Agent 统一输出：没有可用的子会话结果。"
    elif len(set(answers)) == 1 and len(answers[0]) <= 300:
        unified = "Super Agent 统一输出：\n" + answers[0]
        if len(rows) > 1:
            unified += "\n\n（汇总来源：" + " / ".join(sources) + "）"
        governance["preserved_exact"] = True
        governance["llm_used"] = False
        return {"unified_answer": unified, "sources": rows,
                "source_count": len(rows), "governance": governance}
    elif len(rows) == 1:
        unified = "Super Agent 统一输出：\n" + best
    else:
        blocks = []
        for r in rows:
            nm = r.get("session") or r.get("session_id") or "子会话"
            blocks.append("【%s】\n%s" % (nm, r["answer"][:1200]))
        unified = ("Super Agent 统一输出：\n" + "\n\n".join(blocks)
                   + "\n\n综合结论：\n" + best[:2000])
        governance["aggregation"] = "multi_result"
    governance["llm_used"] = False
    return {"unified_answer": unified, "sources": rows,
            "source_count": len(rows), "governance": governance}


def plan(task: str, children) -> dict:
    rows = []
    for c in list(children or [])[:POLICY["max_children"]]:
        if isinstance(c, str):
            sid, name = "", c
        else:
            sid = str((c or {}).get("session_id") or "")
            name = str((c or {}).get("name") or "")
        rows.append({"name": name, "session_id": sid, "status": "queued"})
    return {"schema": "meta_dgtf.super_agent.team_plan.v1",
            "task": str(task or ""), "policy": dict(POLICY),
            "parallel": True, "children": rows,
            "steps": ["govern", "dispatch_parallel", "collect", "unify",
                      "learn", "restore_main"]}

def policy() -> dict:
    return dict(POLICY)


def _append_jsonl(root, name: str, row: dict) -> dict:
    p = Path(root or ".") / EVIDENCE_REL / name
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        with p.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
        return {"ok": True, "path": str(p)}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc)[:200]}


def record_turn_error(root, task: str, error, stage: str = "dsh",
                      session: str = "", retry: bool = False) -> dict:
    row = {"ts": time.time(), "task": str(task or "")[:1000],
           "stage": str(stage or ""), "session": str(session or ""),
           "retry": bool(retry),
           "error": str(error)[:800]}
    _append_jsonl(root, "turn_errors.jsonl", row)
    return row


def record_execution(root, task: str, command: str, output: str,
                     exit_code: int = 0, session_id: str = "",
                     mode: str = "", session_label: str = "",
                     final_answer: str = "", unified=None) -> dict:
    row = {"ts": time.time(), "task": str(task or "")[:1000],
           "command": str(command or "")[:200],
           "output": str(output or "")[:4000],
           "exit_code": int(exit_code or 0),
           "session_id": str(session_id or ""),
           "session_label": str(session_label or ""),
           "mode": str(mode or ""),
           "final_answer": str(final_answer or "")[:4000],
           "unified": dict(unified or {})}
    _append_jsonl(root, "dsh_executions.jsonl", row)
    return row


def run_team(root, task: str, execute_dsh: bool = False) -> dict:
    req = enqueue(root, task)
    return {"schema": "meta_dgtf.super_agent.team_run.v1",
            "task": str(task or ""), "status": "queued",
            "request": req, "execute_dsh": bool(execute_dsh),
            "policy": policy(),
            "evidence_path": str(queue_path(root))}
