# -*- coding: utf-8 -*-
"""SA learning / feedback / iteration detail, for the 小SA panel.

Reads the existing engine data files (learning agenda, notes, facts, skills,
feedback state, self iterations, learning-loop report, failure lessons) and
returns one compact JSON payload. Read-only; no side effects.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SELF = ROOT / "dgtf_memory" / "self"


def _load(p, default=None):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8"))
    except Exception:
        return default if default is not None else {}


def _tail(p, n):
    try:
        lines = Path(p).read_text(encoding="utf-8", errors="replace").splitlines()[-n:]
    except Exception:
        return []
    out = []
    for ln in lines:
        try:
            out.append(json.loads(ln))
        except Exception:
            pass
    return out


def _learning():
    a = _load(SELF / "learning_agenda.json", {}) or {}
    plan = a.get("last_plan") or {}
    sel = plan.get("selected") or plan
    return {
        "enabled": bool(a.get("enabled")),
        "runs": int(a.get("runs") or 0),
        "day_runs": int(a.get("day_runs") or 0),
        "interval_s": a.get("interval_s"),
        "stage_index": a.get("stage_index"),
        "last_run": a.get("last_run"),
        "plan_title": str(sel.get("title") or ""),
        "plan_action": str(sel.get("action") or ""),
        "plan_reason": str(sel.get("reason") or "")[:160],
    }


def _notes(n=5):
    out = []
    for r in _tail(SELF / "learning_notes.jsonl", n):
        g = r.get("goal") or {}
        out.append({
            "ts": r.get("ts"),
            "title": str(g.get("title") or g.get("domain") or ""),
            "action": str(g.get("action") or ""),
            "ok": bool(r.get("ok")),
            "summary": str(r.get("summary") or "")[:320],
        })
    return out


def _facts():
    f = _load(SELF / "learning_facts.json", {}) or {}
    fac = f.get("facts") or {}
    return {"count": len(fac) if hasattr(fac, "__len__") else 0,
            "updated_at": f.get("updated_at")}


def _skills():
    rows = []
    try:
        for ln in (SELF / "skills.jsonl").read_text(
                encoding="utf-8", errors="replace").splitlines():
            try:
                rows.append(json.loads(ln))
            except Exception:
                pass
    except Exception:
        pass
    by = {}
    for r in rows:
        st = str(r.get("status") or "unknown")
        by[st] = by.get(st, 0) + 1
    recent = []
    for r in rows[-5:]:
        name = str(r.get("name") or r.get("goal_pattern") or "")
        if name:
            recent.append(name[:60])
    return {"total": len(rows), "active": by.get("active", 0),
            "candidate": by.get("candidate", 0), "recent": recent}


def _feedback():
    st = _load(SELF / "feedback_state.json", {}) or {}
    lp = st.get("last_practice") or {}
    checks = lp.get("checks") or []
    return {
        "runs": int(st.get("runs") or 0),
        "last_run": st.get("last_run"),
        "practice_ok": sum(1 for c in checks if c.get("ok")),
        "practice_total": len(checks),
        "checks": [str(c.get("name") or "") for c in checks][:8],
        "last_quiz": str(st.get("last_quiz") or "")[:160],
        "last_remediation": str(st.get("last_remediation") or "")[:160],
    }


def _iterations(n=5):
    d = SELF / "iterations"
    rows = []
    try:
        files = sorted(d.glob("*.json"), key=lambda f: f.stat().st_mtime,
                       reverse=True)[:n]
    except Exception:
        files = []
    for f in files:
        rec = _load(f, {}) or {}
        checks = rec.get("checks") or []
        rows.append({
            "id": str(rec.get("id") or f.stem),
            "hypothesis": str(rec.get("hypothesis") or "")[:180],
            "status": str(rec.get("status") or ""),
            "created": str(rec.get("created") or ""),
            "changes": len(rec.get("changes") or []),
            "checks_ok": sum(1 for c in checks if c.get("ok")),
            "checks_total": len(checks),
        })
    return rows


def _report():
    p = ROOT / "docs" / "reports" / "learning_loop_report_latest.md"
    text = ""
    at = ""
    try:
        text = p.read_text(encoding="utf-8", errors="replace")
        for ln in text.splitlines():
            if ln.startswith("生成："):
                at = ln[3:].strip()
                break
    except Exception:
        pass
    return {"path": "docs/reports/learning_loop_report_latest.md",
            "at": at, "text": text[:5000]}


def _failure():
    d = _load(ROOT / "docs" / "reports" / "failure_lessons_latest.json", {}) or {}
    derived = d.get("derived") or []
    recent = [{"id": str(x.get("id") or ""),
               "status": str(x.get("status") or ""),
               "lesson": str(x.get("lesson") or "")}
              for x in derived[:5]]
    return {"at": d.get("at"), "derived": len(derived), "recent": recent}


def build():
    return {
        "ok": True,
        "at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "learning": _learning(),
        "notes": _notes(),
        "facts": _facts(),
        "skills": _skills(),
        "feedback": _feedback(),
        "iterations": _iterations(),
        "report": _report(),
        "failure": _failure(),
    }


__all__ = ["build"]
