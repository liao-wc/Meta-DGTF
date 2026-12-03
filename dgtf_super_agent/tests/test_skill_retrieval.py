# -*- coding: utf-8 -*-
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from dgtf_engine.sa import skill_lifecycle as sl  # noqa: E402


def _active(tmp_path, monkeypatch, name, steps):
    monkeypatch.setattr(sl, 'SKILLS_DIR', tmp_path)
    monkeypatch.setattr(sl, 'SKILLS_PATH', tmp_path / 'skills.jsonl')
    s = sl.propose(name, steps=steps)['skill']
    sl.validate(s['id'], True, 't')
    sl.validate(s['id'], True, 't')
    return s


def test_retrieve_filters_irrelevant(tmp_path, monkeypatch):
    cat = _active(tmp_path, monkeypatch, '缓存击穿处理', ['加互斥锁', '空值缓存'])
    assert sl.SKILLS_PATH.is_file()
    monkeypatch.setattr(sl, 'SKILLS_PATH', tmp_path / 'skills.jsonl')
    assert cat['id'] in [r['id'] for r in sl.retrieve('缓存击穿怎么修', 3)]
    assert sl.retrieve('完全无关的音频转码任务', 3) == []
