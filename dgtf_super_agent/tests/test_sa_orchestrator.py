# -*- coding: utf-8 -*-
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from dgtf_engine.sa import sa_orchestrator as o  # noqa: E402


def test_rule_routes():
    assert o._rule_route('你好') == 'chat'
    assert o._rule_route('读取 README.md 第一行标题') == 'local_tool'
    assert o._rule_route('运行 python -c print(1+1)') == 'task'


def test_decide_remote_planner(monkeypatch):
    def fake(text, history, timeout=8.0):
        return {'ok': True, 'route': 'task', 'reason': 'remote_fast_one_word',
                'tools': ['dsh_agent'], 'plan': []}
    monkeypatch.setattr(o, '_remote_plan', fake)
    d = o.decide('运行 python -c "print(1+1)" 并回答', allow_remote=True)
    assert d['route'] == 'task' and d['planner'] == 'remote'
    assert d['tools'] == ['dsh_agent']


def test_task_never_downgraded_to_chat(monkeypatch):
    def fake(text, history, timeout=8.0):
        return {'ok': True, 'route': 'chat', 'reason': 'x',
                'tools': [], 'plan': []}
    monkeypatch.setattr(o, '_remote_plan', fake)
    d = o.decide('运行 python -c "print(1+1)" 并回答', allow_remote=True)
    assert d['route'] == 'task'

def test_route_cache(monkeypatch):
    calls = {'n': 0}

    def fake(text, history, timeout=8.0):
        calls['n'] += 1
        return {'ok': True, 'route': 'task', 'reason': 'x',
                'tools': ['dsh_agent'], 'plan': []}
    monkeypatch.setattr(o, '_remote_plan', fake)
    o._ROUTE_CACHE.clear()
    q = 'cache-test-task-xyz 运行命令'
    a = o.decide(q, allow_remote=True)
    b = o.decide(q, allow_remote=True)
    assert a['route'] == b['route']
    assert b.get('cached') is True
    assert calls['n'] == 1
