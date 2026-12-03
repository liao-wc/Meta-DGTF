# -*- coding: utf-8 -*-
"""Safe local remediation executor for recurring failure lessons."""
from __future__ import annotations
import json, subprocess, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REMEDIATIONS = ROOT / 'dgtf_memory' / 'learning' / 'lesson_remediations.jsonl'
RECEIPTS = ROOT / 'dgtf_memory' / 'learning' / 'repair_receipts.jsonl'


def _rows(path=None):
    p = Path(path or REMEDIATIONS)
    out = []
    try:
        if p.is_file():
            for line in p.read_text(encoding='utf-8', errors='replace').splitlines():
                try:
                    r = json.loads(line)
                except Exception:  # noqa: BLE001
                    continue
                if isinstance(r, dict):
                    out.append(r)
    except Exception:  # noqa: BLE001
        pass
    return out


def _save(rows, path=None):
    p = Path(path or REMEDIATIONS)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix('.tmp')
    tmp.write_text(''.join(json.dumps(r, ensure_ascii=False) + chr(10)
                           for r in rows[-500:]), encoding='utf-8')
    tmp.replace(p)


def _handler_for(lesson):
    tags = ' '.join(str(x) for x in (lesson.get('tags') or []))
    text = (str(lesson.get('symptom') or '') + ' '
            + str(lesson.get('fix') or '') + ' ' + tags).lower()
    if 'unknown_backend' in text or '未知后端' in text:
        return 'verify_unknown_backend'
    if 'duplicate' in text or '重复' in text:
        return 'compact_skills'
    return 'manual_review'


def open_remediation(lesson, evidence=''):
    lid = str((lesson or {}).get('id') or '')
    if not lid:
        return {}
    rows = _rows()
    for r in rows:
        if r.get('lesson') == lid:
            # 同一教训只保留一条 remediation；再次复发复用它并重置状态。
            r['handler'] = _handler_for(lesson)
            r['evidence'] = str(evidence or '')[:500]
            r['status'] = 'open'
            r['attempts'] = 0
            r['last_result'] = ''
            r['at'] = time.strftime('%Y-%m-%dT%H:%M:%S')
            _save(rows)
            return {'ok': True, 'deduplicated': True, 'remediation': r}
    rec = {'id': 'rem-' + lid, 'lesson': lid,
           'symptom': str(lesson.get('symptom') or '')[:300],
           'handler': _handler_for(lesson),
           'evidence': str(evidence or '')[:500],
           'status': 'open', 'at': time.strftime('%Y-%m-%dT%H:%M:%S'),
           'attempts': 0, 'last_result': ''}
    rows.append(rec)
    _save(rows)
    return {'ok': True, 'remediation': rec}


def _verify_unknown_backend():
    sys.path.insert(0, str(ROOT))
    from dgtf_engine.sa import backend_dispatch as bd
    from dgtf_engine.sa import backend_impls as bi
    reg = bi.build_registry({})
    r = bd.dispatch('remediation verify', {'root': '.', 'backend_timeout_s': 5},
                    registry=reg,
                    planned={'chain': ['__missing_backend__'], 'reasons': [], 'unavailable': []})
    notes = [str(a.get('note') or '') for a in (r.get('attempts') or [])]
    ok = bool(notes) and all('AttributeError' not in n for n in notes)
    return {'ok': ok, 'stop_reason': r.get('stop_reason'), 'notes': notes}


def _compact_skills():
    cp = subprocess.run([sys.executable,
                         str(ROOT / 'scripts' / 'audit_skill_library.py')],
                        cwd=str(ROOT), capture_output=True, text=True,
                        encoding='utf-8', errors='replace', timeout=90)
    rep = ROOT / 'docs' / 'reports' / 'skill_library_audit_latest.json'
    try:
        data = json.loads(rep.read_text(encoding='utf-8'))
    except Exception:  # noqa: BLE001
        data = {}
    return {'ok': cp.returncode == 0 and int(data.get('duplicate_groups') or 0) == 0,
            'exit': cp.returncode, 'duplicate_groups': data.get('duplicate_groups')}


def _write_receipt(rem, result):
    rec = {'schema': 'dgtf.repair_receipt.v1',
           'at': time.strftime('%Y-%m-%dT%H:%M:%S'),
           'remediation': rem.get('id'), 'lesson': rem.get('lesson'),
           'handler': rem.get('handler'), 'status': rem.get('status'),
           'attempts': rem.get('attempts'),
           'evidence': rem.get('evidence'), 'result': result,
           'verified': bool((result or {}).get('ok'))}
    p = Path(RECEIPTS)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open('a', encoding='utf-8') as f:
        f.write(json.dumps(rec, ensure_ascii=False) + chr(10))
    return rec


def receipts(limit: int = 200) -> list:
    p = Path(RECEIPTS)
    rows = []
    try:
        if p.is_file():
            for line in p.read_text(encoding='utf-8', errors='replace').splitlines():
                try:
                    r = json.loads(line)
                except Exception:  # noqa: BLE001
                    continue
                if isinstance(r, dict):
                    rows.append(r)
    except Exception:  # noqa: BLE001
        pass
    return rows[-max(1, int(limit)):]


HANDLERS = {'verify_unknown_backend': _verify_unknown_backend,
            'compact_skills': _compact_skills}


def run_pending(path=None):
    from dgtf_engine.sa import failure_reflection as fr
    rows = _rows(path)
    results = []
    for r in rows:
        if r.get('status') != 'open':
            continue
        r['status'] = 'running'
        r['attempts'] = int(r.get('attempts') or 0) + 1
        h = str(r.get('handler') or 'manual_review')
        if h == 'manual_review':
            r['status'] = 'needs_human'
            r['last_result'] = 'no_safe_handler'
            _write_receipt(r, {'ok': False, 'error': 'no_safe_handler',
                               'needs_human': True})
            results.append({'id': r.get('id'), 'handler': h,
                            'status': r['status']})
            continue
        fn = HANDLERS.get(h)
        try:
            out = fn() if fn else {'ok': False, 'error': 'handler_missing'}
        except Exception as exc:  # noqa: BLE001
            out = {'ok': False, 'error': '%s: %s' % (type(exc).__name__, str(exc)[:200])}
        r['last_result'] = json.dumps(out, ensure_ascii=False)[:800]
        if out.get('ok'):
            r['status'] = 'resolved'
            r['resolved_at'] = time.strftime('%Y-%m-%dT%H:%M:%S')
            if r.get('lesson'):
                fr.reset_observing(str(r.get('lesson')))
        else:
            r['status'] = 'failed'
        results.append({'id': r.get('id'), 'handler': h,
                        'status': r['status'], 'result': out})
        _write_receipt(r, out)
    _save(rows, path)
    return {'ok': all(x.get('status') in ('resolved', 'needs_human') for x in results),
            'n': len(results), 'results': results}


__all__ = ['open_remediation', 'run_pending', 'receipts', 'REMEDIATIONS', 'RECEIPTS']
