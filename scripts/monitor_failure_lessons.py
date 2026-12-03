# -*- coding: utf-8 -*-
"""Monitor whether recorded failure lessons recur; validate after 2 clean checks."""
from __future__ import annotations
import json, ssl, sys, time, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from dgtf_super_agent.src import failure_reflection as fr  # noqa: E402
from dgtf_engine.sa import self_iteration as si  # noqa: E402

TOKEN = (ROOT / 'dgtf_memory' / '.access_token').read_text(encoding='utf-8').strip()
BASE = 'https://127.0.0.1:8765'
CTX = ssl._create_unverified_context()
OUT = ROOT / 'docs' / 'reports' / 'failure_lesson_monitor_latest.json'


def get(path, timeout=45):
    sep = '&' if '?' in path else '?'
    with urllib.request.urlopen(BASE + path + sep + 't=' + TOKEN,
                                context=CTX, timeout=timeout) as r:
        return json.loads(r.read().decode('utf-8', 'replace'))


def _epoch(value):
    try:
        return float(value or 0)
    except (TypeError, ValueError):
        pass
    try:
        import datetime as _dt
        return _dt.datetime.fromisoformat(str(value)).timestamp()
    except Exception:  # noqa: BLE001
        return 0.0


def current_failures():
    rows = []
    try:
        for t in get('/api/tasks').get('tasks') or []:
            if str(t.get('status') or '') in ('error', 'cancelled', 'timeout', 'failed'):
                rows.append({'id': str(t.get('id') or ''),
                             'ts': _epoch(t.get('ended_at') or t.get('created_at')),
                             'text': '%s %s %s' % (t.get('status'), t.get('question'), t.get('error'))})
    except Exception:  # noqa: BLE001
        pass
    try:
        for it in si.list_iterations(limit=50).get('iterations') or []:
            if str(it.get('status') or '') in ('failed', 'rejected'):
                rows.append({'id': str(it.get('id') or ''),
                             'ts': _epoch(it.get('created_at') or it.get('at')),
                             'text': '%s %s %s' % (it.get('status'), it.get('hypothesis'), it.get('error') or it.get('reason'))})
    except Exception:  # noqa: BLE001
        pass
    return rows


def main() -> int:
    rows = fr.summary(1000).get('lessons') or []
    fails = current_failures()
    out = []
    for r in rows:
        lt = fr._tokens(str(r.get('symptom') or '') + ' ' + str(r.get('cause') or ''))
        _at = _epoch(r.get('at'))
        recurring = False
        for f in fails:
            if f.get('id') and f.get('id') == str(r.get('source_id') or ''):
                continue
            if float(f.get('ts') or 0) <= _at:
                continue
            if len(lt & fr._tokens(f.get('text') or '')) >= 2:
                recurring = True
                break
        if recurring:
            res = fr.on_recurrence(str(r.get('id') or ''), evidence='monitor detected recurrence')
        else:
            res = fr.mark_check(str(r.get('id') or ''))
        out.append({'id': r.get('id'), 'recurring': recurring,
                    'status': (res.get('lesson') or {}).get('status'),
                    'checks': (res.get('lesson') or {}).get('checks'),
                    'recurrence': (res.get('lesson') or {}).get('recurrence'),
                    'skill_downgraded': bool(res.get('downgraded'))})
    rep = {'schema': 'dgtf.failure_lesson_monitor.v1',
           'at': time.strftime('%Y-%m-%dT%H:%M:%S'),
           'current_failures': len(fails), 'lessons': len(rows),
           'results': out}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding='utf-8')
    print(json.dumps({'lessons': len(rows), 'results': out}, ensure_ascii=False, indent=1)[:3000])
    return 0


if __name__ == '__main__':
    sys.exit(main())