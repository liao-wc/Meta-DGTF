# -*- coding: utf-8 -*-
"""SA engineering-generation evolution: gaps -> candidate upgrades -> gate -> bump/rollback.

Engineering generation ledger, not a claim of consciousness. Each candidate step
records its own evidence; a failed gate rolls the generation file back.
"""
from __future__ import annotations
import json
import shutil
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EVO_DIR = ROOT / "dgtf_memory" / "evolution"
STATE = EVO_DIR / "generation.json"
SNAPSHOT = EVO_DIR / "capabilities.json"
GAPS = EVO_DIR / "gaps.json"
LESSONS = EVO_DIR / "lessons_backlog.json"
RESEARCH = EVO_DIR / "research.json"
REPORT = ROOT / "docs" / "reports" / "sa_generation_evolution_20261129.json"


def _read_json(p: Path, default=None):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return default


def _desktop_tools():
    try:
        from dgtf_super_agent.src import sa_desktop_mcp
        return [t["name"] for t in sa_desktop_mcp.TOOLS]
    except Exception:  # noqa: BLE001
        return []


def _playbook():
    return _read_json(ROOT / "dgtf_memory" / "tool_playbook.json", {}) or {}


def inventory() -> dict:
    pb = _playbook()
    rows = list(pb.get("tools") or [])
    names = {str(x.get("name") or "") for x in rows}
    desktop = _desktop_tools()
    return {"schema": "meta_dgtf.evolution.inventory.v1",
            "ts": time.time(), "desktop_tools": desktop,
            "desktop_count": len(desktop), "playbook_tools": len(rows),
            "playbook_covering_desktop": len(
                [x for x in desktop if x in names]),
            "missing_playbook": [x for x in desktop if x not in names],
            "capability_groups": sorted({
                str(x.get("group") or "other") for x in rows})}


def _audit_tail(n: int = 3000) -> dict:
    p = ROOT / "dgtf_memory" / "action_audit" / "audit.jsonl"
    pre_errors, closed_bad = Counter(), Counter()
    repairs_ok = repairs_fail = 0
    rows = 0
    if p.is_file():
        lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
        for line in lines[-n:]:
            try:
                r = json.loads(line)
            except Exception:  # noqa: BLE001
                continue
            rows += 1
            if r.get("event") == "playbook_preflight" and not r.get("ok"):
                for e in r.get("errors") or []:
                    pre_errors[str(e)[:120]] += 1
            if r.get("event") == "closed_loop" and r.get("verified") is False:
                closed_bad[str(r.get("tool") or "?")] += 1
            if r.get("event") == "proposal_repair":
                if r.get("ok"):
                    repairs_ok += 1
                else:
                    repairs_fail += 1
    return {"rows": rows, "preflight_errors": pre_errors.most_common(8),
            "closed_loop_failed": closed_bad.most_common(8),
            "proposal_repairs_ok": repairs_ok,
            "proposal_repairs_fail": repairs_fail}


def _recent_failures(limit: int = 120) -> dict:
    d = _read_json(ROOT / "dgtf_memory" / "autonomy" / "goals.json", {}) or {}
    failed = [g for g in d.get("goals") or []
              if str(g.get("status")) == "failed"]
    failed = failed[-limit:]
    reasons = Counter()
    samples = []
    for g in failed:
        reasons[str(g.get("last_error") or "unknown")[:140]] += 1
        if len(samples) < 12:
            samples.append({"title": str(g.get("title") or "")[:80],
                            "error": str(g.get("last_error") or "")[:160]})
    return {"failed_total": len(failed), "reasons": reasons.most_common(8),
            "samples": samples}


def _memory_lessons(limit: int = 600) -> dict:
    p = ROOT / "dgtf_memory" / "autonomy" / "memory.jsonl"
    seen, rows = set(), []
    if p.is_file():
        for line in p.read_text(encoding="utf-8",
                                errors="replace").splitlines()[-limit:]:
            try:
                r = json.loads(line)
            except Exception:  # noqa: BLE001
                continue
            if str(r.get("outcome")) != "failed":
                continue
            lesson = str(r.get("lesson") or "").strip()
            if lesson and lesson not in seen:
                seen.add(lesson)
                rows.append({"title": str(r.get("goal_title") or "")[:80],
                             "lesson": lesson[:400]})
    return {"failed_lessons": rows[:20], "count": len(rows)}


def analyze_gaps() -> dict:
    pb = _playbook()
    names = {str(x.get("name") or "") for x in (pb.get("tools") or [])}
    inv = inventory()
    audit = _audit_tail()
    fails = _recent_failures()
    lessons = _memory_lessons()
    guard = _read_json(ROOT / "dgtf_memory" / "autonomy" /
                       "guardian_heartbeat.json", {}) or {}
    return {"schema": "meta_dgtf.evolution.gaps.v1", "ts": time.time(),
            "inventory": inv, "audit": audit, "failures": fails,
            "lessons": lessons,
            "guard_anomalies": guard.get("project_anomalies") or [],
            "playbook_names": sorted(names)}


def research(queries) -> dict:
    out = {"schema": "meta_dgtf.evolution.research.v1",
           "ts": time.time(), "queries": []}
    try:
        from dgtf_engine.sa import web_search as ws
    except Exception as exc:  # noqa: BLE001
        out["error"] = "%s: %s" % (type(exc).__name__, str(exc)[:160])
        return out
    for q in list(queries or [])[:4]:
        try:
            rows, status = ws.search(str(q), max_results=3)
            out["queries"].append({
                "query": str(q)[:200],
                "pages": [{"title": str(x.get("title") or "")[:120],
                           "url": str(x.get("url") or "")[:300],
                           "snippet": str(x.get("claim") or
                                          x.get("snippet") or "")[:300]}
                          for x in (rows or [])[:3]],
                "status": str(status)[:120]})
        except Exception as exc:  # noqa: BLE001
            out["queries"].append({"query": str(q)[:200],
                                   "error": "%s: %s" % (
                                       type(exc).__name__, str(exc)[:160])})
    return out


def gate() -> dict:
    checks = []
    py = sys.executable
    for name, args in (
            ("action_governor", ["-m", "pytest",
                                 "dgtf_super_agent/tests/test_action_governor.py",
                                 "-q"]),
            ("playbook_coverage", ["-m", "pytest",
                                   "dgtf_super_agent/tests/test_tool_playbook_coverage.py",
                                   "-q"]),
            ("playbook_check", ["scripts/tool_playbook_check.py"]),
            ("mutual_watch", ["-m", "pytest",
                              "dgtf_super_agent/tests/test_mutual_watch.py",
                              "-q"])):
        try:
            p = subprocess.run([py, *args], cwd=str(ROOT),
                               capture_output=True, text=True,
                               encoding="utf-8", errors="replace",
                               timeout=180)
            checks.append({"name": name, "ok": p.returncode == 0,
                           "tail": (p.stdout or "")[-300:]})
        except Exception as exc:  # noqa: BLE001
            checks.append({"name": name, "ok": False,
                           "tail": "%s: %s" % (type(exc).__name__, exc)})
    return {"ok": all(c["ok"] for c in checks), "checks": checks}


def evolve(apply: bool = False, do_research: bool = False) -> dict:
    EVO_DIR.mkdir(parents=True, exist_ok=True)
    st = _read_json(STATE, {}) or {}
    prev = int(st.get("generation") or 1)
    gaps = analyze_gaps()
    steps = [
        {"id": "gap_snapshot", "action": "write_gap_snapshot",
         "required": True, "evidence": str(GAPS)},
        {"id": "failure_lessons", "action": "write_lessons_backlog",
         "required": True, "evidence": str(LESSONS),
         "count": gaps["lessons"]["count"]},
        {"id": "capability_snapshot", "action": "snapshot_capabilities",
         "required": True, "evidence": str(SNAPSHOT)},
    ]
    if do_research:
        steps.append({"id": "research", "action": "web_research",
                      "required": False, "evidence": str(RESEARCH),
                      "queries": [
                          "Windows UI Automation desktop automation best practices",
                          "self-improving agent failure memory loop design",
                          "MCP tool orchestration verification patterns"]})
    steps.append({"id": "generation_bump", "action": "bump_generation",
                  "required": True, "from": prev, "to": prev + 1})
    if not apply:
        return {"ok": True, "applied": False, "generation": prev,
                "gaps": gaps, "plan": steps}
    backup = EVO_DIR / ("generation.bak_%s.json"
                        % time.strftime("%Y%m%d_%H%M%S"))
    if STATE.is_file():
        shutil.copy2(STATE, backup)
    results = []

    def step(step):
        try:
            if step["action"] == "write_gap_snapshot":
                GAPS.write_text(json.dumps(gaps, ensure_ascii=False, indent=1),
                                encoding="utf-8")
            elif step["action"] == "write_lessons_backlog":
                old = _read_json(LESSONS, {}) or {}
                old_rows = list(old.get("lessons") or [])
                seen = {x.get("lesson") for x in old_rows}
                for x in gaps["lessons"]["failed_lessons"]:
                    if x.get("lesson") not in seen:
                        old_rows.append(x)
                        seen.add(x.get("lesson"))
                LESSONS.write_text(json.dumps(
                    {"schema": "meta_dgtf.evolution.lessons.v1",
                     "ts": time.time(), "lessons": old_rows[-200:]},
                    ensure_ascii=False, indent=1), encoding="utf-8")
            elif step["action"] == "snapshot_capabilities":
                SNAPSHOT.write_text(json.dumps(gaps["inventory"],
                                               ensure_ascii=False, indent=1),
                                    encoding="utf-8")
            elif step["action"] == "web_research":
                r = research(step.get("queries"))
                RESEARCH.write_text(json.dumps(r, ensure_ascii=False,
                                               indent=1),
                                    encoding="utf-8")
                if r.get("error"):
                    return {"id": step["id"], "ok": False,
                            "skipped": True, "evidence": step["evidence"],
                            "error": r.get("error")}
            results.append({"id": step["id"], "ok": True,
                            "evidence": step.get("evidence")})
            return {"id": step["id"], "ok": True,
                    "evidence": step.get("evidence")}
        except Exception as exc:  # noqa: BLE001
            return {"id": step["id"], "ok": False,
                    "error": "%s: %s" % (type(exc).__name__,
                                         str(exc)[:200])}

    step_results = []
    for s in steps:
        if s["action"] == "bump_generation":
            continue
        step_results.append(step(s))
    required_ok = all(r.get("ok") or r.get("skipped")
                      for r, s in zip(step_results, steps)
                      if s.get("required"))
    candidate = {"schema": "meta_dgtf.evolution.generation.v1",
                 "generation": prev + 1, "previous_generation": prev,
                 "updated": time.strftime("%Y-%m-%dT%H:%M:%S"),
                 "inventory": gaps["inventory"],
                 "gaps_summary": {
                     "preflight_errors": gaps["audit"]["preflight_errors"],
                     "closed_loop_failed": gaps["audit"]["closed_loop_failed"],
                     "proposal_repairs_ok": gaps["audit"].get(
                         "proposal_repairs_ok"),
                     "proposal_repairs_fail": gaps["audit"].get(
                         "proposal_repairs_fail"),
                     "failed_reasons": gaps["failures"]["reasons"][:6],
                     "guard_anomalies": gaps["guard_anomalies"]},
                 "steps": step_results}
    STATE.write_text(json.dumps(candidate, ensure_ascii=False, indent=1),
                     encoding="utf-8")
    g = gate()
    ok = bool(required_ok and g["ok"])
    if not ok:
        if backup.is_file():
            shutil.copy2(backup, STATE)
        else:
            STATE.unlink(missing_ok=True)
    out = {"ok": ok, "applied": ok, "rolled_back": not ok,
           "generation": (prev + 1 if ok else prev),
           "previous_generation": prev,
           "steps": step_results, "gate": g, "gaps": gaps}
    REPORT.write_text(json.dumps(out, ensure_ascii=False, indent=1),
                      encoding="utf-8")
    return out
