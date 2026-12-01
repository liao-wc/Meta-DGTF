# -*- coding: utf-8 -*-
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import importlib.util
spec = importlib.util.spec_from_file_location(
    'multi_agent_llm', ROOT / 'scripts' / 'multi_agent_llm.py')
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


def test_normalize():
    assert mod._norm('答案：16。') == '16'
    assert mod._norm(' Answer: 16 ') == '16'


def test_consensus(monkeypatch, tmp_path):
    monkeypatch.setattr(mod, 'OUT', tmp_path / 'm.json')
    def fake(role, system, task, timeout=90.0):
        return {'role': role, 'ok': True,
                'answer': '16' if role == 'solver_a' else '16',
                'ms': 5, 'tokens': 10}
    monkeypatch.setattr(mod, 'ask', fake)
    rep = mod.run_parallel('q', expected='16')
    assert rep['consensus'] == '16'
    assert rep['expected_ok'] is True
    assert rep['worker_count'] == 2

def test_verifier_confirm(monkeypatch, tmp_path):
    monkeypatch.setattr(mod, 'OUT', tmp_path / 'm.json')
    monkeypatch.setattr(mod, 'ask', lambda role, system, task, timeout=90.0: {
        'role': role, 'ok': True, 'answer': '16', 'ms': 5, 'tokens': 10})
    monkeypatch.setattr(mod, 'verify_answers', lambda task, workers, expected='': {
        'ok': True, 'agree': True, 'answer': '16', 'ms': 5, 'tokens': 10})
    rep = mod.run_verified('q', expected='16')
    assert rep['verifier_confirmed'] is True
    assert rep['final_answer'] == '16'
    assert rep['expected_ok'] is True
    assert rep['worker_count'] == 2
