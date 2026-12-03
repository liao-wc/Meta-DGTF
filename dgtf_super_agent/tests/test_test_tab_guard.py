# -*- coding: utf-8 -*-
"""Test-tab ownership: close only owned tabs, never user tabs."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from dgtf_engine.sa import test_tab_guard as tg  # noqa: E402


class FakeTabs:
    def __init__(self):
        self.seq = 100
        self.closed = []
        self.user_tabs = [1, 2, 3]

    def tabs_new(self, p):
        self.seq += 1
        return {'ok': True, 'tab_id': self.seq}

    def tabs_close(self, p):
        tid = int(p.get('tab_id') or 0)
        if tid in self.user_tabs:
            raise AssertionError('refused to close user tab')
        self.closed.append(tid)
        return {'ok': True, 'tab_id': tid}


def test_close_only_owned_and_receipt(tmp_path, monkeypatch):
    monkeypatch.setattr(tg, 'RECEIPT_DIR', tmp_path)
    f = FakeTabs()
    g = tg.TestTabGuard(f, browser_id=1, label='unit')
    t1 = g.open('https://example.com/a')
    t2 = g.open('https://example.com/b')
    assert t1 in g.owned and t2 in g.owned
    r = g.close_all()
    assert r['ok'] is True
    assert sorted(r['closed']) == sorted([t1, t2])
    assert not r['remaining']
    assert all(x not in f.user_tabs for x in f.closed)
    rec = json.loads((tmp_path / (g.session_id + '.json')).read_text(encoding='utf-8'))
    assert rec['ok'] is True
    assert rec['label'] == 'unit'


def test_refuses_to_close_unowned_tab(tmp_path, monkeypatch):
    monkeypatch.setattr(tg, 'RECEIPT_DIR', tmp_path)
    f = FakeTabs()
    g = tg.TestTabGuard(f, browser_id=1)
    r = g.close_owned(1)
    assert r['ok'] is False
    assert 'not_owned' in r['error']
    assert f.closed == []


def test_early_close_is_recorded_in_receipt(tmp_path, monkeypatch):
    monkeypatch.setattr(tg, 'RECEIPT_DIR', tmp_path)
    f = FakeTabs()
    g = tg.TestTabGuard(f, label='early-close')
    t1 = g.open('https://example.com/a')
    assert g.close_owned(t1)['ok'] is True
    r = g.close_all()
    assert r['ok'] is True
    assert r['closed'] == [t1]
    rec = json.loads((tmp_path / (g.session_id + '.json')).read_text(encoding='utf-8'))
    assert rec['closed'] == [t1]


def test_context_manager_cleans_up(tmp_path, monkeypatch):
    monkeypatch.setattr(tg, 'RECEIPT_DIR', tmp_path)
    f = FakeTabs()
    with tg.TestTabGuard(f, label='ctx') as g:
        g.open('https://example.com')
    assert not g.owned
    assert f.closed