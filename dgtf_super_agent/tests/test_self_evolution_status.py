# -*- coding: utf-8 -*-
import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))


def _mod():
    p = ROOT / "scripts" / "self_evolution_status.py"
    spec = importlib.util.spec_from_file_location("self_evolution_status", p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_build_gaps_health_pending_and_external():
    m = _mod()
    snap = {
        "health": {"warnings": ["x"], "balance_guard": {"amount_cny": 0.5}},
        "autonomy": {"pending_proposals": 1, "pending_titles": ["t"],
                     "human_gates": [{"id": "h"}],
                     "external_gates": [{"id": "e"}]},
        "guard": {"project_anomalies": ["evidence_stale"]},
        "evidence": {"acceptance": {"exists": True, "age_h": 1.0},
                     "ui_all_views": {"exists": True, "age_h": 7.0}},
    }
    gaps = m.build_gaps(snap)
    kinds = [g["kind"] for g in gaps]
    assert "health_warnings" in kinds
    assert "balance_below_stop" in kinds
    assert "pending_proposals" in kinds
    assert "guard_evidence_stale" in kinds
    assert "ui_all_views_stale" in kinds
    assert "human_gate" in kinds and "external_gate" in kinds
    fixable = [g for g in gaps if not g.get("external")]
    assert all(g["kind"] not in ("human_gate", "external_gate") for g in fixable)
