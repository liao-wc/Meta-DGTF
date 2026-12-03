# -*- coding: utf-8 -*-
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from dgtf_super_agent.src import failure_reflection as fr  # noqa: E402
from dgtf_super_agent.src import lesson_remediation as lr  # noqa: E402
from dgtf_engine.sa import skill_lifecycle as sl  # noqa: E402


def test_recurrence_remediation_roundtrip(tmp_path, monkeypatch):
    monkeypatch.setattr(fr, 'LESSONS', tmp_path / 'lessons.jsonl')
    monkeypatch.setattr(fr, 'RECURRENCES', tmp_path / 'recs.jsonl')
    monkeypatch.setattr(lr, 'REMEDIATIONS', tmp_path / 'rems.jsonl')
    monkeypatch.setattr(lr, 'RECEIPTS', tmp_path / 'receipts.jsonl')
    monkeypatch.setattr(sl, 'SKILLS_DIR', tmp_path)
    monkeypatch.setattr(sl, 'SKILLS_PATH', tmp_path / 'skills.jsonl')
    monkeypatch.setattr(lr, 'HANDLERS', {'verify_unknown_backend': lambda: {'ok': True}})
    lesson = fr.record('dispatch 未知后端 AttributeError', 'None.run',
                       '记录 backend_not_found', '无 AttributeError',
                       tags=['unknown_backend'])['lesson']
    prop = sl.propose('未知后端修复', steps=['判空', '继续降级'])
    fr.link_skill(lesson['id'], prop['skill']['id'])
    sl.validate(prop['skill']['id'], True, 't')
    sl.validate(prop['skill']['id'], True, 't')
    rec = fr.on_recurrence(lesson['id'], 'test recurrence')
    assert rec['remediation']['remediation']['status'] == 'open'
    out = lr.run_pending()
    assert out['ok'] and out['results'][0]['status'] == 'resolved'
    row = next(r for r in fr._rows() if r['id'] == lesson['id'])
    assert row['status'] == 'observing' and row['recurrence'] == 0
    skill = next(r for r in sl._load() if r['id'] == prop['skill']['id'])
    assert skill['status'] == 'candidate'
    assert (tmp_path / 'receipts.jsonl').is_file()
    assert lr.receipts(10)[0]['verified'] is True
    # 同教训再次复用时复用单行，不追加重复 ID
    fr.on_recurrence(lesson['id'], 'again')
    assert len(lr._rows()) == 1


def test_unknown_handler_requires_human(tmp_path, monkeypatch):
    monkeypatch.setattr(fr, 'LESSONS', tmp_path / 'lessons.jsonl')
    monkeypatch.setattr(fr, 'RECURRENCES', tmp_path / 'recs.jsonl')
    monkeypatch.setattr(lr, 'REMEDIATIONS', tmp_path / 'rems.jsonl')
    monkeypatch.setattr(lr, 'RECEIPTS', tmp_path / 'receipts.jsonl')
    lesson = fr.record('无法安全自动修复的问题', 'unknown', '需人工', '人工确认', tags=['other'])['lesson']
    fr.on_recurrence(lesson['id'], 'need human')
    out = lr.run_pending()
    assert out['ok'] is True
    assert out['results'][0]['status'] == 'needs_human'
    receipt = lr.receipts(10)[0]
    assert receipt['verified'] is False
