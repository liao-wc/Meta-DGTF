# -*- coding: utf-8 -*-
import sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from dgtf_engine.sa import backend_dispatch as bd  # noqa: E402


class Slow:
    name = 'slow'; kind = bd.KIND_CHAT; cost = 0; quality = 1
    def run(self, task, ctx, emit=None):
        time.sleep(5)
        return bd.BackendResult(ok=True, answer='slow')


class Fast:
    name = 'fast'; kind = bd.KIND_CHAT; cost = 0; quality = 1
    def run(self, task, ctx, emit=None):
        return bd.BackendResult(ok=True, answer='fast')


class Reg:
    def __init__(self, m): self.m = m
    def get(self, n): return self.m.get(n)


def test_timeout_then_fallback():
    r = bd.dispatch('x', {'backend_timeout_s': 0.2}, registry=Reg({'slow': Slow(), 'fast': Fast()}),
                    planned={'chain': ['slow', 'fast'], 'reasons': [], 'unavailable': []})
    assert r['ok'] is True and r['backend'] == 'fast'
    assert r['attempts'][0]['timeout'] is True
    assert 'backend_timeout' in r['attempts'][0]['note']


def test_timeout_only_all_failed():
    r = bd.dispatch('x', {'backend_timeout_s': 0.2}, registry=Reg({'slow': Slow()}),
                    planned={'chain': ['slow'], 'reasons': [], 'unavailable': []})
    assert r['ok'] is False and r['stop_reason'] == 'all_failed'
    assert r['attempts'][0]['timeout'] is True