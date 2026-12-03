# -*- coding: utf-8 -*-
"""Low balance fields and RemoteBackend gating (no network)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from dgtf_super_agent.src import remote_balance as rb  # noqa: E402
from dgtf_engine.sa.backend_impls import RemoteBackend  # noqa: E402


def test_balance_fields_low_and_ok():
    low = rb._balance_fields({"totals": [0.4]})
    assert low["low_balance"] is True
    assert low["amount_cny"] == 0.4
    ok = rb._balance_fields({"totals": [8.0]})
    assert ok["low_balance"] is False


def test_remote_gated_on_low_balance(monkeypatch):
    monkeypatch.setattr(rb, "check_balance", lambda *a, **kw: {
        "usable": True, "low_balance": True, "amount_cny": 0.5,
        "threshold_cny": 1.0, "probe": {}})
    ok, why = RemoteBackend().available({})
    assert not ok and "余额低" in why
    ok2, _ = RemoteBackend().available({"allow_low_balance": True})
    assert ok2
