# -*- coding: utf-8 -*-
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from dgtf_engine.sa import backend_dispatch as bd  # noqa: E402


class Fast:
    name='fast'; kind=bd.KIND_CHAT; cost=0; quality=1
    def run(self, task, ctx, emit=None):
        return bd.BackendResult(ok=True, answer='fast')


class Reg:
    def __init__(self, m): self.m=m
    def get(self, n): return self.m.get(n)


def test_unknown_backend_is_recorded_and_skipped():
    r=bd.dispatch('x',{'backend_timeout_s':2},registry=Reg({'fast':Fast()}),
                  planned={'chain':['__missing__','fast'],'reasons':[],'unavailable':[]})
    assert r['ok'] is True and r['backend']=='fast'
    assert r['attempts'][0]['note']=='backend_not_found'
    assert 'AttributeError' not in r['attempts'][0]['note']


def test_unknown_backend_only_all_failed():
    r=bd.dispatch('x',{},registry=Reg({}),
                  planned={'chain':['__missing__'],'reasons':[],'unavailable':[]})
    assert r['ok'] is False and r['stop_reason']=='all_failed'
    assert r['attempts'][0]['note']=='backend_not_found'