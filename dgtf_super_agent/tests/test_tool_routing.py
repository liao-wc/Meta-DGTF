# -*- coding: utf-8 -*-
import json
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from dgtf_engine.sa import team_dispatch as td  # noqa: E402


def test_route_basic():
    assert td.route('统计项目下 .py 文件数量')['worker'] == 'count_files'
    assert td.route('运行能力矩阵脚本')['worker'] == 'run_script'
    assert td.route('本机总内存是多少')['worker'] == 'memory_search'
    assert td.route('让隔离 agent 回答')['worker'] == 'sa_isolated'


def test_retry_recovery(tmp_path, monkeypatch):
    state = {'n': 0}

    def flaky(args):
        state['n'] += 1
        if state['n'] == 1:
            raise RuntimeError('transient')
        return {'ok': True, 'value': 7}

    monkeypatch.setitem(td.WORKERS, 'flaky', flaky)
    monkeypatch.setattr(td, 'MANIFEST', tmp_path / 'm.json')
    specs = [{'title': 'flaky', 'worker': 'flaky', 'retries': 1}]
    m = td.dispatch(specs, max_workers=1, root=tmp_path)
    assert m['done'] == 1
    res = (m['results'][0].get('task') or {}).get('result') or ''
    assert '7' in res


def test_fallback_recovery(tmp_path, monkeypatch):
    def bad(args):
        raise RuntimeError('down')

    monkeypatch.setitem(td.WORKERS, 'bad', bad)
    monkeypatch.setattr(td, 'MANIFEST', tmp_path / 'm2.json')
    specs = [{'title': 'fallback', 'worker': 'bad', 'retries': 0,
              'fallback': {'worker': 'count_files',
                           'args': {'path': str(tmp_path), 'pattern': '*.py',
                                    'skip': []}}}]
    m = td.dispatch(specs, max_workers=1, root=tmp_path)
    assert m['done'] == 1
