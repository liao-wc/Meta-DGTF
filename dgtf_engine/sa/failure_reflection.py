# -*- coding: utf-8 -*-
"""Failure reflection memory: persist lessons and retrieve them before new tasks."""
from __future__ import annotations
import hashlib, json, re, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LESSONS = ROOT / 'dgtf_memory' / 'learning' / 'failure_lessons.jsonl'
RECURRENCES = ROOT / 'dgtf_memory' / 'learning' / 'failure_recurrences.jsonl'


def _now():
    return time.strftime('%Y-%m-%dT%H:%M:%S')


def _rows():
    out = []
    try:
        if LESSONS.is_file():
            for line in LESSONS.read_text(encoding='utf-8', errors='replace').splitlines():
                try:
                    r = json.loads(line)
                except Exception:  # noqa: BLE001
                    continue
                if isinstance(r, dict):
                    out.append(r)
    except Exception:  # noqa: BLE001
        pass
    return out


def _sig(symptom: str, cause: str) -> str:
    raw = (str(symptom or '') + '|' + str(cause or ''))[:600]
    return hashlib.sha1(raw.encode('utf-8', 'replace')).hexdigest()[:16]


def record(symptom: str, cause: str, fix: str, verify: str,
           source: str = '', source_id: str = '', tags=None) -> dict:
    symptom = str(symptom or '').strip()[:600]
    cause = str(cause or '').strip()[:600]
    fix = str(fix or '').strip()[:800]
    verify = str(verify or '').strip()[:500]
    if not symptom:
        return {'ok': False, 'error': 'symptom_required'}
    sig = _sig(symptom, cause)
    for r in _rows():
        if r.get('signature') == sig:
            return {'ok': True, 'deduplicated': True, 'lesson': r}
    rec = {'id': 'lesson-' + sig, 'signature': sig,
           'symptom': symptom, 'cause': cause, 'fix': fix,
           'verify': verify, 'source': str(source)[:80],
           'source_id': str(source_id)[:120],
           'tags': [str(x)[:40] for x in (tags or [])][:8],
           'at': _now(), 'uses': 0, 'status': 'observing',
           'checks': 0, 'recurrence': 0, 'last_checked': ''}
    LESSONS.parent.mkdir(parents=True, exist_ok=True)
    with LESSONS.open('a', encoding='utf-8') as f:
        f.write(json.dumps(rec, ensure_ascii=False) + chr(10))
    return {'ok': True, 'lesson': rec}


def _save_rows(rows: list) -> None:
    LESSONS.parent.mkdir(parents=True, exist_ok=True)
    tmp = LESSONS.with_suffix('.tmp')
    tmp.write_text(''.join(json.dumps(r, ensure_ascii=False) + chr(10)
                           for r in rows[-1000:]), encoding='utf-8')
    tmp.replace(LESSONS)


def reset_observing(lesson_id: str) -> dict:
    rows = _rows()
    for r in rows:
        if str(r.get('id')) != str(lesson_id):
            continue
        r['status'] = 'observing'
        r['checks'] = 0
        r['recurrence_total'] = int(r.get('recurrence_total') or 0) + int(r.get('recurrence') or 0)
        r['recurrence'] = 0
        r['last_checked'] = ''
        r['last_remediated'] = _now()
        _save_rows(rows)
        return {'ok': True, 'lesson': r}
    return {'ok': False, 'error': 'lesson_not_found'}


def on_recurrence(lesson_id: str, evidence: str = '') -> dict:
    """Reopen a lesson: status recurring, downgrade its active skill to candidate."""
    res = mark_check(lesson_id, recurring=True)
    lesson = res.get('lesson') or {}
    if not res.get('ok'):
        return res
    sid = str(lesson.get('skill_id') or '')
    downgraded = False
    if sid:
        try:
            from dgtf_engine.sa import skill_lifecycle as _sl
            _cur = next((x for x in (_sl.summary(500).get('skills') or [])
                         if str(x.get('id')) == sid), {})
            if str(_cur.get('status')) == 'active':
                _sl.set_status(sid, 'candidate')
                downgraded = True
        except Exception:  # noqa: BLE001
            downgraded = False
    ev = {'at': _now(), 'lesson': str(lesson_id),
          'symptom': str(lesson.get('symptom') or '')[:300],
          'evidence': str(evidence or '')[:500], 'skill': sid,
          'skill_downgraded': downgraded}
    try:
        RECURRENCES.parent.mkdir(parents=True, exist_ok=True)
        with RECURRENCES.open('a', encoding='utf-8') as f:
            f.write(json.dumps(ev, ensure_ascii=False) + chr(10))
    except Exception:  # noqa: BLE001
        pass
    try:
        from dgtf_engine.sa import lesson_remediation as _lr
        _rem = _lr.open_remediation(lesson, evidence)
    except Exception:  # noqa: BLE001
        _rem = {}
    return {'ok': True, 'lesson': lesson, 'downgraded': downgraded,
            'event': ev, 'remediation': _rem}


def link_skill(lesson_id: str, skill_id: str) -> dict:
    rows = _rows()
    for r in rows:
        if str(r.get('id')) != str(lesson_id):
            continue
        r['skill_id'] = str(skill_id or '')
        _save_rows(rows)
        return {'ok': True, 'lesson': r}
    return {'ok': False, 'error': 'lesson_not_found'}


def mark_check(lesson_id: str, recurring: bool = False,
               evidence: str = "") -> dict:
    """记录一次观察；★ [SA V0.16.25] 带 evidence 时同一证据只计一次。

    evidence 由 monitor 传入真实成功任务的 id（如 task:abc）；重复轮询同一个
    成功任务不会把 checks 刷到 2 而把“没再复发”当验证。无 evidence 的旧调用
    保持原语义（selfcheck/既有判据）。
    """
    rows = _rows()
    for r in rows:
        if str(r.get('id')) != str(lesson_id):
            continue
        if recurring:
            r['recurrence'] = int(r.get('recurrence') or 0) + 1
            r['status'] = 'recurring'
        else:
            ev = str(evidence or '').strip()[:200]
            _seen = list(r.get('check_evidence') or [])
            if ev and ev in _seen:
                r['last_checked'] = _now()
                return {'ok': True, 'lesson': r, 'deduplicated': True}
            r['checks'] = int(r.get('checks') or 0) + 1
            if ev:
                _seen.append(ev)
                r['check_evidence'] = _seen[-20:]
                r['last_check_evidence'] = ev
            if int(r.get('recurrence') or 0) == 0 and int(r['checks']) >= 2:
                r['status'] = 'validated'
        r['last_checked'] = _now()
        _save_rows(rows)
        return {'ok': True, 'lesson': r}
    return {'ok': False, 'error': 'lesson_not_found'}


def _tokens(text: str) -> set:
    low = str(text or '').lower()
    toks = set(re.findall(r'[a-z0-9_]+', low))
    for seq in re.findall(r'[\u4e00-\u9fff]+', low):
        for n in (2, 3):
            toks.update(seq[i:i + n] for i in range(max(0, len(seq) - n + 1)))
    return toks


def lessons(goal: str = '', limit: int = 3) -> list:
    rows = _rows()
    if not rows:
        return []
    toks = _tokens(goal)
    scored = []
    for r in rows:
        _tag_text = ' '.join(str(x) for x in (r.get('tags') or []))
        score = len(toks & _tokens(str(r.get('symptom') or '') + ' ' + _tag_text)) * 2
        score += len(toks & _tokens(str(r.get('fix') or '')))
        score += min(2, int(r.get('uses') or 0))
        scored.append((score, str(r.get('at') or ''), r))
    scored.sort(key=lambda x: (x[0], x[1]), reverse=True)
    if toks:
        _pos = [x for x in scored if x[0] > 0]
        if not _pos:
            return []
        scored = _pos
    return [r for _, _, r in scored[:max(1, int(limit or 3))]]


def prompt_block(goal: str = '', limit: int = 3) -> str:
    rows = lessons(goal, limit)
    if not rows:
        return ''
    lines = ['【失败教训参考（来自真实失败轨迹，必须验证后再用）】']
    for r in rows:
        lines.append('- 症状：%s' % str(r.get('symptom') or '')[:220])
        if r.get('cause'):
            lines.append('  原因：%s' % str(r.get('cause'))[:220])
        if r.get('fix'):
            lines.append('  修复：%s' % str(r.get('fix'))[:300])
        if r.get('verify'):
            lines.append('  验证：%s' % str(r.get('verify'))[:200])
    return chr(10).join(lines) + chr(10)


def summary(limit: int = 200) -> dict:
    rows = _rows()
    return {'total': len(rows), 'lessons': rows[-max(1, int(limit)):]}


__all__ = ['record', 'mark_check', 'reset_observing', 'on_recurrence', 'link_skill', 'lessons', 'prompt_block', 'summary', 'LESSONS', 'RECURRENCES']
