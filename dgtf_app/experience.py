# -*- coding: utf-8 -*-
"""Long-term experience journal for the unified Super Agent.

Small, local, append-only memory: completed runs are recorded by task and
outcome; similar tasks receive a short "previous experience" block in the
governed prompt. No network, no secrets.
"""
from __future__ import annotations

import json
import os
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


def _quality(rec: dict) -> float:
    q = 0.0
    status = str((rec or {}).get("status") or "")
    final = str((rec or {}).get("final") or "")
    q += 0.5 if status == "done" else 0.1
    q += 0.2 if final.strip() else 0.0
    q += 0.2 if len(final) >= 80 else 0.0
    q += 0.1 if not str((rec or {}).get("error") or "") else 0.0
    return round(min(1.0, q), 3)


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
           "final": str(run.get("final") or "")[:600],
           "error": str(run.get("error") or "")[:200]}
    rec["quality"] = _quality(rec)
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
            _q = float(rec.get("quality") or _quality(rec))
            scored.append((score * (0.5 + _q), rec))
    scored.sort(key=lambda x: (-x[0], -float(x[1].get("ts") or 0)))
    return [r for _, r in scored[:max(1, int(limit))]]




def feedback(run_id: str, rating: int, note: str = "") -> dict:
    """Attach a human rating (1..5) to an experience record."""
    rid = str(run_id or "").strip()
    try:
        rating = max(1, min(5, int(rating)))
    except Exception:
        return {"ok": False, "error": "invalid_rating"}
    if not rid:
        return {"ok": False, "error": "run_id_required"}
    with _LOCK:
        try:
            if not JOURNAL.is_file():
                return {"ok": False, "error": "journal_missing"}
            lines = JOURNAL.read_text(encoding="utf-8",
                                      errors="replace").splitlines()
            out = []
            found = False
            updated = None
            for line in lines:
                try:
                    rec = json.loads(line)
                except Exception:
                    out.append(line)
                    continue
                if str(rec.get("id") or "") == rid:
                    found = True
                    old_q = float(rec.get("quality") or _quality(rec))
                    new_q = round(min(1.0, max(0.0, old_q * 0.6
                                              + (rating / 5.0) * 0.4)), 3)
                    rec["quality"] = new_q
                    rec.setdefault("feedback", []).append(
                        {"ts": round(time.time(), 3), "rating": rating,
                         "note": str(note or "")[:300]})
                    rec["feedback"] = rec["feedback"][-20:]
                    updated = {"ok": True, "id": rid, "rating": rating,
                               "quality": new_q,
                               "feedback_count": len(rec["feedback"])}
                out.append(json.dumps(rec, ensure_ascii=False))
            if not found:
                return {"ok": False, "error": "run_not_found"}
            tmp = JOURNAL.with_suffix(".tmp")
            tmp.write_text("\n".join(out) + "\n", encoding="utf-8")
            os.replace(tmp, JOURNAL)
            return updated or {"ok": True, "id": rid}
        except Exception as exc:
            return {"ok": False, "error": str(exc)[:200]}


def stats(limit: int = 500) -> dict:
    rows = recent(limit)
    if not rows:
        return {"ok": True, "total": 0, "done": 0, "error": 0,
                "avg_quality": 0.0, "high_quality": 0}
    qs = [float(r.get("quality") or _quality(r)) for r in rows]
    return {"ok": True, "total": len(rows),
            "done": sum(1 for r in rows if str(r.get("status")) == "done"),
            "error": sum(1 for r in rows if str(r.get("status")) != "done"),
            "avg_quality": round(sum(qs) / len(qs), 3),
            "high_quality": sum(1 for q in qs if q >= 0.8)}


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
