# -*- coding: utf-8 -*-
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from dgtf_engine.sa import failure_reflection as fr  # noqa: E402


def test_record_dedup_and_retrieve(tmp_path, monkeypatch):
    monkeypatch.setattr(fr, 'LESSONS', tmp_path / 'lessons.jsonl')
    r1 = fr.record('取消任务后状态悬挂', 'cancelled 状态未收敛',
                   'cancel 后轮询 terminal，看门狗强制 cancelled',
                   'retry 成功', tags=['task', 'cancelled'])
    assert r1['ok'] and not r1.get('deduplicated')
    r2 = fr.record('取消任务后状态悬挂', 'cancelled 状态未收敛', 'x', 'y')
    assert r2.get('deduplicated') is True
    block = fr.prompt_block('任务取消 retry 状态', 3)
    assert '失败教训参考' in block
    assert '取消任务后状态悬挂' in block


def test_empty(tmp_path, monkeypatch):
    monkeypatch.setattr(fr, 'LESSONS', tmp_path / 'none.jsonl')
    assert fr.prompt_block('x') == ''


def test_mark_check_validates_after_two_clean(tmp_path, monkeypatch):
    monkeypatch.setattr(fr, 'LESSONS', tmp_path / 'lessons.jsonl')
    r = fr.record('测试失败', 'err', '修复', '验证')['lesson']
    fr.mark_check(r['id'])
    assert fr._rows()[0]['status'] == 'observing'
    fr.mark_check(r['id'])
    assert fr._rows()[0]['status'] == 'validated'
    fr.mark_check(r['id'], recurring=True)
    assert fr._rows()[0]['status'] == 'recurring'


def test_recurrence_reopens_and_downgrades(tmp_path, monkeypatch):
    monkeypatch.setattr(fr, 'LESSONS', tmp_path / 'lessons.jsonl')
    monkeypatch.setattr(fr, 'RECURRENCES', tmp_path / 'recurrences.jsonl')
    rec = fr.record('复发测试', 'err', '修复', '验证')['lesson']
    fr.link_skill(rec['id'], 'skill-test')
    orig = fr.mark_check
    def fake_mark(lid, recurring=False):
        r = fr._rows()
        for x in r:
            if x['id'] == lid:
                x['status'] = 'recurring'
                x['recurrence'] = int(x.get('recurrence') or 0) + 1
                fr._save_rows(r)
                return {'ok': True, 'lesson': x}
        return {'ok': False}
    monkeypatch.setattr(fr, 'mark_check', fake_mark)
    try:
        res = fr.on_recurrence(rec['id'], 'boom')
    finally:
        monkeypatch.setattr(fr, 'mark_check', orig)
    assert res['ok'] and res['lesson']['status'] == 'recurring'
    assert (tmp_path / 'recurrences.jsonl').is_file()


def test_no_relevant_lesson_returns_empty(tmp_path, monkeypatch):
    monkeypatch.setattr(fr, 'LESSONS', tmp_path / 'lessons.jsonl')
    fr.record('缓存击穿导致超时', 'cache miss', '加锁', '命中缓存', tags=['cache'])
    assert fr.prompt_block('完全无关的硬件盘点任务') == ''