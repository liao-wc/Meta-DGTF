# -*- coding: utf-8 -*-
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from dgtf_super_agent.src import chat_orchestrator as co  # noqa: E402


def test_tool_task_not_direct(monkeypatch):
    assert co.run_direct_chat('修改文件并运行测试')['ok'] is False


def test_remote_wins(monkeypatch):
    def fake(task, ctx, reg, planned=None):
        chain = (planned or {}).get('chain') or []
        if chain and chain[0] == 'remote':
            return {'ok': True, 'answer': 'remote-answer', 'backend': 'remote',
                    'attempts': []}
        return {'ok': True, 'answer': 'local-answer', 'backend': 'mission',
                'attempts': []}
    monkeypatch.setattr(co.bd, 'dispatch', fake)
    monkeypatch.setattr(co.bd, 'needs_tools', lambda *a, **k: False)
    monkeypatch.setattr(co.bd, 'write_intent', lambda *a, **k: False)
    r = co.run_direct_chat('你好', timeout=10)
    assert r['ok'] and r['backend'] == 'remote'
    assert r['answer'] == 'remote-answer'


def test_local_fallback(monkeypatch):
    def fake(task, ctx, reg, planned=None):
        chain = (planned or {}).get('chain') or []
        if chain and chain[0] == 'remote':
            return {'ok': False, 'backend': 'remote', 'attempts': []}
        return {'ok': True, 'answer': 'local-answer', 'backend': 'mission',
                'attempts': []}
    monkeypatch.setattr(co.bd, 'dispatch', fake)
    monkeypatch.setattr(co.bd, 'needs_tools', lambda *a, **k: False)
    monkeypatch.setattr(co.bd, 'write_intent', lambda *a, **k: False)
    r = co.run_direct_chat('你好', timeout=10)
    assert r['ok'] and r['backend'] == 'mission'
    assert r['answer'] == 'local-answer'

def test_answer_quality_rejects_bad():
    assert co.answer_quality('你好', '') == (False, 'empty')
    assert co.answer_quality('你好', '你好') == (False, 'question_echo')
    assert co.answer_quality('你好', 'DSH 执行失败：x')[0] is False
    assert co.answer_quality('你好', '好的，我是 SA。')[0] is True


def test_bad_remote_answer_uses_local(monkeypatch):
    calls = {'n': 0}

    def fake(task, ctx, reg, planned=None):
        chain = (planned or {}).get('chain') or []
        if chain and chain[0] == 'remote':
            calls['n'] += 1
            return {'ok': True, 'answer': '你好', 'backend': 'remote',
                    'attempts': []}
        return {'ok': True, 'answer': '本地有效回答', 'backend': 'mission',
                'attempts': []}
    monkeypatch.setattr(co.bd, 'dispatch', fake)
    monkeypatch.setattr(co.bd, 'needs_tools', lambda *a, **k: False)
    monkeypatch.setattr(co.bd, 'write_intent', lambda *a, **k: False)
    r = co.run_direct_chat('你好', timeout=10)
    assert r['ok'] and r['backend'] == 'mission'
    assert r['answer'] == '本地有效回答'
