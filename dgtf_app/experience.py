# -*- coding: utf-8 -*-
"""Long-term experience journal for the unified Super Agent.

Small, local, append-only memory: completed runs are recorded by task and
outcome; similar tasks receive a short "previous experience" block in the
governed prompt. No network, no secrets.
"""
from __future__ import annotations

import json
import re
import time
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
JOURNAL = ROOT / "dgtf_memory" / "agent_console" / "experience_journal.jsonl"
_LOCK = threading.Lock()
_TERMINAL = {"done", "error", "timeout", "interrupted", "canceled"}
_TERM_RE = re.compile(r"[A-Za-z0-9_]{2,}|[\u4e00-\u9fff]{2,4}")


def _terms(text: str) -> set:
    return {t.lower() for t in _TERM_RE.findall(str(text or ""))}


def record(run: dict) -> bool:
    if not isinstance(run, dict):
        return False
    rid = str(run.get("id") or "")
    task = str(run.get("task") or "").strip()
    status = str(run.get("status") or "")
    if not rid or not task or status not in _TERMINAL:
        return False
    rec = {"ts": round(time.time(), 3), "id": rid, "task": task[:600],
           "status": status, "kind": str(run.get("kind") or ""),
           "route": str(run.get("route") or ""),
           "final": str(run.get("final") or "")[:600]}
    with _LOCK:
        try:
            seen = set()
            if JOURNAL.is_file():
                for line in JOURNAL.read_text(encoding="utf-8",
                                             errors="replace").splitlines()[-500:]:
                    try:
                        seen.add(str(json.loads(line).get("id") or ""))
                    except Exception:
                        pass
            if rid in seen:
                return False
            JOURNAL.parent.mkdir(parents=True, exist_ok=True)
            with JOURNAL.open("a", encoding="utf-8") as f:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            return True
        except Exception:
            return False


def recent(limit: int = 20) -> list:
    try:
        if not JOURNAL.is_file():
            return []
        out = []
        for line in JOURNAL.read_text(encoding="utf-8",
                                      errors="replace").splitlines()[-max(1, int(limit)):]:
            try:
                out.append(json.loads(line))
            except Exception:
                pass
        return list(reversed(out))
    except Exception:
        return []


def recall(task: str, limit: int = 3) -> list:
    want = _terms(task)
    if not want:
        return []
    scored = []
    for rec in recent(200):
        have = _terms(str(rec.get("task") or "")) | _terms(str(rec.get("final") or ""))
        if not have:
            continue
        score = len(want & have)
        if score > 0:
            scored.append((score, rec))
    scored.sort(key=lambda x: (-x[0], -float(x[1].get("ts") or 0)))
    return [r for _, r in scored[:max(1, int(limit))]]


def prompt_block(task: str) -> str:
    hits = recall(task, 3)
    if not hits:
        return ""
    lines = ["历史经验（仅作参考，不要照搬）："]
    for h in hits:
        lines.append("- 类似任务：%s\n  上次结果(%s)：%s" % (
            str(h.get("task") or "")[:160],
            str(h.get("status") or ""),
            str(h.get("final") or "")[:220]))
    return "\n".join(lines) + "\n\n"
