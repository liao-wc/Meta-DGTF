# -*- coding: utf-8 -*-
import json
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from dgtf_engine.sa import team_dispatch as td  # noqa: E402


def test_count_files_worker(tmp_path):
    (tmp_path / 'a.py').write_text('x', encoding='utf-8')
    (tmp_path / 'b.md').write_text('x', encoding='utf-8')
    r = td._count_files({'path': str(tmp_path), 'pattern': '*.py', 'skip': []})
    assert r['ok'] is True and r['count'] == 1


def test_dispatch_parallel(tmp_path, monkeypatch):
    monkeypatch.setattr(td, 'MANIFEST', tmp_path / 'dispatch.json')
    specs = [
        {'title': 'count py', 'worker': 'count_files',
         'args': {'path': str(tmp_path), 'pattern': '*.py', 'skip': []}},
        {'title': 'count md', 'worker': 'count_files',
         'args': {'path': str(tmp_path), 'pattern': '*.md', 'skip': []}},
    ]
    (tmp_path / 'a.py').write_text('x', encoding='utf-8')
    (tmp_path / 'b.md').write_text('x', encoding='utf-8')
    m = td.dispatch(specs, max_workers=2, root=tmp_path)
    assert m['done'] == 2 and m['blocked'] == 0
    assert m['parallel_workers'] == 2
    assert (tmp_path / 'dispatch.json').is_file()


def test_dispatch_dag_waves(tmp_path, monkeypatch):
    monkeypatch.setattr(td, 'MANIFEST', tmp_path / 'dag.json')
    (tmp_path / 'a.py').write_text('x', encoding='utf-8')
    specs = [
        {'key': 'A', 'title': 'A', 'worker': 'count_files',
         'args': {'path': str(tmp_path), 'pattern': '*.py', 'skip': []}},
        {'key': 'B', 'title': 'B', 'blocked_by_keys': ['A'],
         'worker': 'count_files',
         'args': {'path': str(tmp_path), 'pattern': '*.md', 'skip': []}},
    ]
    m = td.dispatch(specs, max_workers=2, root=tmp_path)
    assert m['done'] == 2 and m['blocked'] == 0
    assert m['dag_used'] is True
    assert m['waves'] >= 2
