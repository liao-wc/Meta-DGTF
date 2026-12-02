# -*- coding: utf-8 -*-
import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))


def _load_script():
    p = ROOT / "scripts" / "propose_outputs_confirmations.py"
    spec = importlib.util.spec_from_file_location("propose_outputs_confirmations", p)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_run_errors_policy_hold_baseline_and_growth(tmp_path, monkeypatch):
    mod = _load_script()
    pol = tmp_path / "autonomy_policy.json"
    pol.write_text(json.dumps({
        "decisions": {
            "run-errors": {
                "decision": "hold",
                "baseline": {"error": 31, "interrupted": 90},
                "max_factor": 1.15,
                "reason": "history preserved",
            }
        }
    }, ensure_ascii=False), encoding="utf-8")
    monkeypatch.setattr(mod, "POLICY_CANDIDATES", [pol])
    d = {"run_status": {"error": 31, "interrupted": 90}}
    ok, why = mod._policy_hold("run-errors", d)
    assert ok is True and "history preserved" in why
    d2 = {"run_status": {"error": 40, "interrupted": 90}}
    ok2, why2 = mod._policy_hold("run-errors", d2)
    assert ok2 is False and why2.startswith("metric_growth:")
    d3 = {"run_status": {"error": 31, "interrupted": 110}}
    ok3, _ = mod._policy_hold("run-errors", d3)
    assert ok3 is False
