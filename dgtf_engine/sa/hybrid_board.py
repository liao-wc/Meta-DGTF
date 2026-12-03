# -*- coding: utf-8 -*-
"""Durable shared task board for hybrid arms (executor/reviewer split)."""
from __future__ import annotations
import json, os, time, uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BOARD = ROOT / "dgtf_memory" / "hybrid_board.json"


def _load() -> dict:
    try:
        return json.loads(BOARD.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return {"schema": "meta_dgtf.hybrid_board.v1", "tasks": []}


def _save(d: dict) -> None:
    BOARD.parent.mkdir(parents=True, exist_ok=True)
    tmp = BOARD.with_suffix(".tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    tmp.replace(BOARD)


def create(goal: str, subtasks) -> dict:
    d = _load()
    task = {"id": "hb-" + uuid.uuid4().hex[:10], "goal": str(goal)[:500],
            "created": time.time(),
            "status": "running", "subtasks": []}
    for i, st in enumerate(subtasks):
        task["subtasks"].append({
            "id": "st-%d" % (i + 1), "arm": st.get("arm"),
            "role": st.get("role"), "action": st.get("action"),
            "status": "pending", "evidence": None, "result": None,
            "updated": None})
    d.setdefault("tasks", []).append(task)
    d["tasks"] = d["tasks"][-50:]
    _save(d)
    return task


def update(task_id: str, subtask_id: str, **fields) -> dict:
    d = _load()
    task = next((x for x in d.get("tasks") or [] if x.get("id") == task_id),
                None)
    if not task:
        return {}
    st = next((x for x in task.get("subtasks") or []
               if x.get("id") == subtask_id), None)
    if not st:
        return {}
    st.update(fields)
    st["updated"] = time.time()
    _save(d)
    return st


def finish(task_id: str, status: str, verdict: dict = None) -> dict:
    d = _load()
    task = next((x for x in d.get("tasks") or [] if x.get("id") == task_id),
                None)
    if task:
        task["status"] = status
        task["verdict"] = verdict or {}
        task["finished"] = time.time()
        _save(d)
    return task or {}
