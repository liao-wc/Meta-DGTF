# -*- coding: utf-8 -*-
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dgtf_app import balance_policy as bp  # noqa: E402


def test_policy():
    assert bp.evaluate(3.0)['warn'] is False and bp.evaluate(3.0)['stop'] is False
    assert bp.evaluate(1.5)['warn'] is True and bp.evaluate(1.5)['stop'] is False
    assert bp.evaluate(0.9)['stop'] is True
    assert bp.evaluate(None)['reason'] == 'unknown_balance'