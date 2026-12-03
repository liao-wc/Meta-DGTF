# -*- coding: utf-8 -*-
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from dgtf_engine.sa import skill_lifecycle as sl  # noqa: E402


def test_retired_signature_not_recreated(tmp_path, monkeypatch):
    monkeypatch.setattr(sl, 'SKILLS_DIR', tmp_path)
    monkeypatch.setattr(sl, 'SKILLS_PATH', tmp_path / 'skills.jsonl')
    a = sl.propose('重复技能', steps=['s1', 's2'])['skill']
    sl.set_status(a['id'], 'retired')
    b = sl.propose('重复技能', steps=['s1', 's2'])
    assert b.get('deduplicated') is True
    assert b['skill']['id'] == a['id']
    assert len(sl._load()) == 1