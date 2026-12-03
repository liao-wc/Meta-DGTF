# -*- coding: utf-8 -*-
"""Acceptance: evolution ledger exists, capability inventory clean, gate passes."""
from __future__ import annotations
import json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from dgtf_engine.sa import evolution  # noqa: E402

st = evolution._read_json(evolution.STATE, {}) or {}
inv = evolution.inventory()
g = evolution.gate()
out = {"ok": bool(int(st.get("generation") or 0) >= 2)
       and not inv.get("missing_playbook") and bool(g.get("ok")),
       "generation": st.get("generation"),
       "previous_generation": st.get("previous_generation"),
       "desktop_count": inv.get("desktop_count"),
       "playbook_tools": inv.get("playbook_tools"),
       "missing_playbook": inv.get("missing_playbook"),
       "capability_groups": inv.get("capability_groups"),
       "gate": {"ok": g.get("ok"),
                "checks": [{"name": c.get("name"), "ok": c.get("ok")}
                           for c in g.get("checks") or []]}}
(ROOT / "docs" / "reports" /
 "evolution_acceptance_20261129.json").write_text(
    json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps({"ok": out["ok"], "generation": out["generation"],
                  "desktop_count": out["desktop_count"],
                  "gate_ok": out["gate"]["ok"]}, ensure_ascii=False))
raise SystemExit(0 if out["ok"] else 1)
