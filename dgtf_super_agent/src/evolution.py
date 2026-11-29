# -*- coding: utf-8 -*-
"""SA engineering-generation evolution: inventory -> plan -> gate -> bump/rollback.

This is an engineering generation ledger, not a claim of consciousness.
Every bump must pass real gates; failed gates roll back the previous snapshot.
"""
from __future__ import annotations
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EVO_DIR = ROOT / "dgtf_memory" / "evolution"
STATE = EVO_DIR / "generation.json"
SNAPSHOT = EVO_DIR / "capabilities.json"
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
    covered = [x for x in desktop if x in names]
    return {
        "schema": "meta_dgtf.evolution.inventory.v1",
        "ts": time.time(),
        "desktop_tools": desktop,
        "desktop_count": len(desktop),
        "playbook_tools": len(rows),
        "playbook_covering_desktop": len(covered),
        "missing_playbook": [x for x in desktop if x not in names],
        "capability_groups": sorted({
            str(x.get("group") or "other") for x in rows}),
    }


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
            ok = p.returncode == 0
            out = (p.stdout or "")[-400:]
        except Exception as exc:  # noqa: BLE001
            ok, out = False, "%s: %s" % (type(exc).__name__, exc)
        checks.append({"name": name, "ok": ok, "tail": out})
    return {"ok": all(c["ok"] for c in checks), "checks": checks}


def evolve(apply: bool = False) -> dict:
    EVO_DIR.mkdir(parents=True, exist_ok=True)
    st = _read_json(STATE, {}) or {}
    prev = int(st.get("generation") or 1)
    inv = inventory()
    plan = []
    if inv["missing_playbook"]:
        plan.append({"action": "document_missing_tools",
                     "tools": inv["missing_playbook"]})
    plan.append({"action": "snapshot_capabilities",
                 "desktop_count": inv["desktop_count"],
                 "playbook_tools": inv["playbook_tools"]})
    plan.append({"action": "bump_generation",
                 "from": prev, "to": prev + 1})
    if not apply:
        return {"ok": True, "applied": False, "inventory": inv,
                "plan": plan, "generation": prev}
    # Backup previous state, write candidate, gate, rollback on failure.
    backup = EVO_DIR / ("generation.bak_%s.json"
                        % time.strftime("%Y%m%d_%H%M%S"))
    if STATE.is_file():
        shutil.copy2(STATE, backup)
    candidate = {"schema": "meta_dgtf.evolution.generation.v1",
                 "generation": prev + 1,
                 "previous_generation": prev,
                 "updated": time.strftime("%Y-%m-%dT%H:%M:%S"),
                 "inventory": inv,
                 "plan": plan}
    STATE.write_text(json.dumps(candidate, ensure_ascii=False, indent=1),
                     encoding="utf-8")
    SNAPSHOT.write_text(json.dumps(inv, ensure_ascii=False, indent=1),
                        encoding="utf-8")
    g = gate()
    if not g["ok"]:
        if backup.is_file():
            shutil.copy2(backup, STATE)
        else:
            STATE.unlink(missing_ok=True)
        out = {"ok": False, "applied": False, "rolled_back": True,
               "inventory": inv, "gate": g, "generation": prev}
    else:
        out = {"ok": True, "applied": True, "rolled_back": False,
               "inventory": inv, "gate": g, "generation": prev + 1,
               "previous_generation": prev}
    REPORT.write_text(json.dumps(out, ensure_ascii=False, indent=1),
                      encoding="utf-8")
    return out
