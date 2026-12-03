# -*- coding: utf-8 -*-
"""Skill lifecycle: candidate -> validated -> active -> retired.

Candidate skills are derived from *verified* tool trajectories. Promotion
requires at least two successful validations and no more failures than
successes. Active skills are offered to the planner as hints, never as
pre-approved execution: every use must be re-verified.
"""
from __future__ import annotations

import hashlib
import json
import re
import threading
import time
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILLS_DIR = ROOT / "dgtf_memory" / "self"
SKILLS_PATH = SKILLS_DIR / "skills.jsonl"
RETRIEVALS = ROOT / "dgtf_memory" / "learning" / "skill_retrievals.jsonl"
_LOCK = threading.RLock()
REQUIRED_SUCCESS = 2


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S")


def _load() -> list:
    rows = []
    try:
        if SKILLS_PATH.is_file():
            for line in SKILLS_PATH.read_text(encoding="utf-8",
                                              errors="replace").splitlines():
                try:
                    rows.append(json.loads(line))
                except Exception:
                    pass
    except Exception:
        pass
    return rows


def _save(rows: list) -> None:
    SKILLS_DIR.mkdir(parents=True, exist_ok=True)
    tmp = SKILLS_PATH.with_suffix(".tmp")
    tmp.write_text("".join(json.dumps(x, ensure_ascii=False) + chr(10)
                           for x in rows[-500:]), encoding="utf-8")
    tmp.replace(SKILLS_PATH)


def _sig(name: str, steps: list) -> str:
    raw = str(name or "") + "|" + "|".join(str(x) for x in (steps or []))
    return hashlib.sha1(raw.encode("utf-8", "replace")).hexdigest()[:16]


def _tokens(text: str) -> set:
    low = str(text or "").lower()
    toks = set(re.findall(r"[A-Za-z0-9_]+", low))
    # 中文按 2/3-gram 展开，避免不重叠分块导致“覆盖缺口/直证门”匹配不上。
    for seq in re.findall(r"[\u4e00-\u9fff]+", low):
        for n in (2, 3):
            toks.update(seq[i:i + n] for i in range(max(0, len(seq) - n + 1)))
    return toks


def propose(name: str, goal_pattern: str = "", steps=None, tools=None,
            verifier: str = "", provenance=None, preconditions=None) -> dict:
    name = str(name or "").strip()[:160]
    if not name:
        return {"ok": False, "error": "name_required"}
    steps = [str(x)[:300] for x in (steps or []) if str(x).strip()][:12]
    tools = list(dict.fromkeys(str(x)[:80] for x in (tools or []) if str(x).strip()))[:20]
    sig = _sig(name, steps)
    with _LOCK:
        rows = _load()
        for r in rows:
            if r.get("signature") == sig:
                return {"ok": True, "skill": r, "deduplicated": True,
                        "retired_duplicate": r.get("status") == "retired"}
        sid = "skill-" + uuid.uuid4().hex[:10]
        rec = {"id": sid, "name": name, "signature": sig,
               "goal_pattern": str(goal_pattern or name)[:300],
               "preconditions": [str(x)[:200] for x in (preconditions or [])][:10],
               "steps": steps, "tools": tools,
               "verifier": str(verifier or "")[:500],
               "status": "candidate", "success_count": 0, "fail_count": 0,
               "evidence": [str(x)[:500] for x in (provenance or [])][:20],
               "created": time.time(), "updated": _now(), "last_used": 0}
        rows.append(rec)
        _save(rows)
        return {"ok": True, "skill": rec}


def observe_run(run: dict) -> dict:
    """Offer a candidate from a completed run with tool evidence."""
    run = dict(run or {})
    if str(run.get("status") or "") not in ("done", "ok", "success"):
        return {"ok": True, "created": False, "reason": "not_success"}
    tools = []
    steps = []
    for ev in (run.get("evidence") or []):
        if isinstance(ev, dict):
            t = str(ev.get("type") or ev.get("tool") or "")
            if t:
                tools.append(t)
                steps.append(t + ((":" + str(ev.get("path") or "")[:120])
                                  if ev.get("path") else ""))
    if not tools:
        return {"ok": True, "created": False, "reason": "no_tool_evidence"}
    task = str(run.get("task") or "")[:160]
    return propose("轨迹：" + task if task else "工具轨迹",
                   goal_pattern=task, steps=steps or ["tool:" + t for t in tools],
                   tools=tools, provenance=[str(x) for x in (run.get("evidence") or [])][:5])


def validate(skill_id: str, passed: bool, evidence: str = "",
             note: str = "") -> dict:
    with _LOCK:
        rows = _load()
        for r in rows:
            if str(r.get("id")) != str(skill_id):
                continue
            if passed:
                r["success_count"] = int(r.get("success_count") or 0) + 1
            else:
                r["fail_count"] = int(r.get("fail_count") or 0) + 1
            if evidence:
                r.setdefault("evidence", []).append(str(evidence)[:500])
            r["updated"] = _now()
            r["last_validation"] = {"passed": bool(passed),
                                    "note": str(note or "")[:300], "at": _now()}
            if (r.get("status") == "candidate"
                    and int(r.get("success_count") or 0) >= REQUIRED_SUCCESS
                    and int(r.get("success_count") or 0) > int(r.get("fail_count") or 0)):
                r["status"] = "active"
                r["promoted_at"] = _now()
            if int(r.get("fail_count") or 0) >= 3 and r.get("status") == "active":
                r["status"] = "retired"
                r["retired_at"] = _now()
            _save(rows)
            return {"ok": True, "skill": r}
    return {"ok": False, "error": "skill_not_found"}


def set_status(skill_id: str, status: str) -> dict:
    if status not in ("candidate", "active", "retired"):
        return {"ok": False, "error": "bad_status"}
    with _LOCK:
        rows = _load()
        for r in rows:
            if str(r.get("id")) == str(skill_id):
                r["status"] = status
                r["updated"] = _now()
                if status == "active":
                    r["promoted_at"] = _now()
                if status == "retired":
                    r["retired_at"] = _now()
                _save(rows)
                return {"ok": True, "skill": r}
    return {"ok": False, "error": "skill_not_found"}


def retrieve(goal: str, limit: int = 3) -> list:
    rows = [r for r in _load() if r.get("status") in ("active", "candidate")]
    toks = _tokens(goal)
    scored = []
    for r in rows:
        rel = len(toks & _tokens(
            str(r.get("name") or "") + " "
            + str(r.get("goal_pattern") or "") + " "
            + " ".join(r.get("steps") or [])))
        score = 4 if r.get("status") == "active" else 1
        score += rel * 2
        score += min(3, int(r.get("success_count") or 0))
        scored.append((rel, score, r))
    if toks:
        # 只返回与目标真实相关的技能；没有就直接返回空，避免 active 状态污染提示。
        scored = [x for x in scored if x[0] > 0]
        if not scored:
            return []
    scored.sort(key=lambda x: (-x[0], -x[1],
                               -float(x[2].get("last_used") or 0)))
    return [r for _, _, r in scored[:max(1, int(limit or 3))]]


def mark_used(skill_id: str) -> None:
    with _LOCK:
        rows = _load()
        for r in rows:
            if str(r.get("id")) == str(skill_id):
                r["last_used"] = time.time()
                r["use_count"] = int(r.get("use_count") or 0) + 1
                _save(rows)
                return


def log_retrieval(goal: str, rows: list, relevant_n: int = 0) -> dict:
    rec = {"at": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "goal": str(goal or "")[:300],
           "n": len(rows or []),
           "relevant_n": int(relevant_n or 0),
           "relevant": bool(int(relevant_n or 0) > 0),
           "ids": [str(r.get("id") or "") for r in (rows or [])][:5],
           "names": [str(r.get("name") or "")[:120] for r in (rows or [])][:5]}
    try:
        RETRIEVALS.parent.mkdir(parents=True, exist_ok=True)
        with RETRIEVALS.open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + chr(10))
    except Exception:  # noqa: BLE001
        pass
    return rec


def retrieval_stats(limit: int = 500) -> dict:
    rows = []
    try:
        if RETRIEVALS.is_file():
            for line in RETRIEVALS.read_text(encoding="utf-8", errors="replace").splitlines():
                try:
                    r = json.loads(line)
                except Exception:  # noqa: BLE001
                    continue
                if isinstance(r, dict):
                    rows.append(r)
    except Exception:  # noqa: BLE001
        pass
    total = len(rows)
    hits = sum(1 for r in rows if int(r.get("n") or 0) > 0)
    rel = sum(1 for r in rows if r.get("relevant"))
    return {"total": total, "hits": hits,
            "hit_ratio": round(hits / total, 3) if total else 0.0,
            "relevant_hits": rel,
            "relevant_ratio": round(rel / total, 3) if total else 0.0,
            "recent": rows[-max(1, int(limit)):]}


def prompt_block(goal: str) -> str:
    rows = retrieve(goal, 3)
    try:
        _gt = _tokens(goal)
        _rel = sum(1 for r in rows
                   if _gt & _tokens(str(r.get("name") or "") + " "
                                    + str(r.get("goal_pattern") or "") + " "
                                    + " ".join(r.get("steps") or [])))
        log_retrieval(goal, rows, _rel)
    except Exception:  # noqa: BLE001
        pass
    if not rows:
        return ""
    lines = ["【可复用技能参考（必须重新验证，不得盲信）】"]
    for r in rows:
        lines.append("- %s（%s，成功 %s/失败 %s）" % (
            r.get("name"), r.get("status"),
            r.get("success_count"), r.get("fail_count")))
        if r.get("tools"):
            lines.append("  工具：" + "、".join(r.get("tools") or []))
        if r.get("steps"):
            lines.append("  步骤：" + "；".join(r.get("steps") or [])[:800])
        for sid in [r.get("id")]:
            try:
                mark_used(str(sid))
            except Exception:
                pass
    return chr(10).join(lines) + chr(10)


def summary(limit: int = 50) -> dict:
    rows = _load()
    active = [r for r in rows if r.get("status") == "active"]
    cand = [r for r in rows if r.get("status") == "candidate"]
    return {"ok": True, "total": len(rows), "active": len(active),
            "candidate": len(cand), "path": str(SKILLS_PATH),
            "skills": rows[-max(1, int(limit or 50)):]}


__all__ = ["propose", "observe_run", "validate", "set_status", "retrieve",
           "prompt_block", "summary", "mark_used", "SKILLS_PATH",
           "log_retrieval", "retrieval_stats", "RETRIEVALS"]
