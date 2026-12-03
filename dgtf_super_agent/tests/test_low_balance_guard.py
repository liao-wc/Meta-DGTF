# -*- coding: utf-8 -*-
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from dgtf_engine.sa import backend_dispatch as bd  # noqa: E402


class B:
    def __init__(self, name, kind='chat', cost=0, quality=2):
        self.name = name; self.kind = kind; self.cost = cost; self.quality = quality
    def available(self, ctx): return True, ''


class Reg:
    def __init__(self, rows): self.rows = rows
    def all(self): return self.rows
    def get(self, name): return next((b for b in self.rows if b.name == name), None)


def test_low_balance_blocks_paid():
    rows = [B('free', cost=0), B('paid', cost=3)]
    p = bd.plan('hello', {'low_balance': True}, Reg(rows))
    assert 'paid' not in p['chain']
    assert 'free' in p['chain']
    assert any('低余额' in r for r in p['reasons'])


def test_normal_keeps_paid_possible():
    rows = [B('free', cost=0), B('paid', cost=3, quality=4)]
    p = bd.plan('hello', {}, Reg(rows))
    assert 'paid' in p['chain'] and 'free' in p['chain']