# -*- coding: utf-8 -*-
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from dgtf_engine.sa import tool_audit as ta  # noqa: E402


def test_append_and_recent(tmp_path, monkeypatch):
    monkeypatch.setattr(ta, 'LOG', tmp_path / 'audit.jsonl')
    ta.append('sid-1', '测试任务', {'ok': True, 'backend': 'local_edit',
                                    'detail': 'file_edit', 'path': 'a.md',
                                    'backup': 'b.md'})
    ta.append('sid-1', '失败任务', {'ok': False, 'backend': 'local_fs',
                                    'error': 'file_not_found'})
    rows = ta.recent(limit=10)
    assert len(rows) == 2
    assert rows[0]['ok'] is True and rows[0]['path'] == 'a.md'
    assert rows[1]['ok'] is False and 'file_not_found' in rows[1]['error']
