# -*- coding: utf-8 -*-
"""DSH subagent continuable 的 SA 适配：保存子 Agent 对话，可继续同一子 Agent。"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

REL = Path("dgtf_memory") / "agent_console" / "subagents"
MAX_MESSAGES = 120


def _dir(root=None) -> Path:
    return Path(root or ".") / REL


def _path(root, sid) -> Path:
    return _dir(root) / (str(sid or "unknown") + ".json")


def save(root, sid, task="", messages=None, output="", error="",
         status="done") -> bool:
    p = _path(root, sid)
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        msgs = list(messages or [])[-MAX_MESSAGES:]
        rec = {"schema": "meta_dgtf.sa_subagent.v1",
               "subagent_id": str(sid or ""),
               "task": str(task or "")[:4000],
               "messages": msgs,
               "output": str(output or "")[:8000],
               "error": str(error or "")[:1000],
               "status": str(status or "done")[:40],
               "updated_at": time.time()}
        tmp = p.with_name(p.name + ".tmp")
        tmp.write_text(json.dumps(rec, ensure_ascii=False), encoding="utf-8")
        os.replace(str(tmp), str(p))
        return True
    except Exception:
        return False


def load(root, sid) -> dict:
    try:
        p = _path(root, sid)
        if not p.is_file():
            return {}
        obj = json.loads(p.read_text(encoding="utf-8"))
        return obj if isinstance(obj, dict) else {}
    except Exception:
        return {}


def list_recent(root, limit=20) -> list:
    rows = []
    try:
        for p in sorted(_dir(root).glob("*.json"),
                        key=lambda x: x.stat().st_mtime, reverse=True):
            try:
                obj = json.loads(p.read_text(encoding="utf-8"))
            except Exception:
                continue
            if isinstance(obj, dict):
                rows.append({"subagent_id": obj.get("subagent_id"),
                             "task": str(obj.get("task") or "")[:200],
                             "status": obj.get("status"),
                             "updated_at": obj.get("updated_at")})
            if len(rows) >= max(1, int(limit or 20)):
                break
    except Exception:
        pass
    return rows
