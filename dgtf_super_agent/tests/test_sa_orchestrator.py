# -*- coding: utf-8 -*-
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from dgtf_super_agent.src import sa_orchestrator as o  # noqa: E402


def test_rule_routes():
    assert o._rule_route('你好') == 'chat'
    assert o._rule_route('读取 README.md 第一行标题') == 'local_tool'
    assert o._rule_route('运行 python -c print(1+1)') == 'task'


def test_decide_remote_planner(monkeypatch):
    def fake(task, ctx, reg, planned=None):
        return {'ok': True, 'answer': '{"route":"task","reason":"需要执行","tools":["shell"],"plan":["运行命令"]}',
                'attempts': [{'ms': 12}]}
    monkeypatch.setattr(o.bd, 'dispatch', fake)
    d = o.decide('运行 python -c "print(1+1)" 并回答', allow_remote=True)
    assert d['route'] == 'task' and d['planner'] == 'remote'
    assert d['tools'] == ['shell']


def test_task_never_downgraded_to_chat(monkeypatch):
    def fake(task, ctx, reg, planned=None):
        return {'ok': True, 'answer': '{"route":"chat","reason":"闲聊","tools":[],"plan":[]}',
                'attempts': [{'ms': 5}]}
    monkeypatch.setattr(o.bd, 'dispatch', fake)
    d = o.decide('运行 python -c "print(1+1)" 并回答', allow_remote=True)
    assert d['route'] == 'task'
