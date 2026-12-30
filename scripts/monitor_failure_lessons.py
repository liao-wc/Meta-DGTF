# -*- coding: utf-8 -*-
"""Monitor whether recorded failure lessons recur; validate after 2 clean checks."""
from __future__ import annotations
import json, ssl, sys, time, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from dgtf_engine.sa import failure_reflection as fr  # noqa: E402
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


def current_successes():
    """真实成功任务（用于“相关任务已成功”的验证检查；不是按时间空转）。"""
    rows = []
    try:
        for t in get('/api/tasks').get('tasks') or []:
            if str(t.get('status') or '') in ('done', 'success', 'ok', 'completed'):
                rows.append({'id': str(t.get('id') or ''),
                             'ts': _epoch(t.get('ended_at') or t.get('created_at')),
                             'text': '%s %s' % (t.get('question'), t.get('final') or '')})
    except Exception:  # noqa: BLE001
        pass
    return rows


def main() -> int:
    rows = fr.summary(1000).get('lessons') or []
    fails = current_failures()
    oks = current_successes()
    out = []
    for r in rows:
        lt = fr._tokens(str(r.get('symptom') or '') + ' ' + str(r.get('cause') or ''))
        _at = _epoch(r.get('at'))
        # 复发检测与成功验证都只看“教训记录/最近修复之后”的新观察；修复后
        # 需重新积累两类证据，不能拿修复前的旧成功当验证。
        _since = max(_at, _epoch(r.get('last_remediated') or 0))
        recurring = False
        for f in fails:
            if f.get('id') and f.get('id') == str(r.get('source_id') or ''):
                continue
            if float(f.get('ts') or 0) <= _since:
                continue
            if len(lt & fr._tokens(f.get('text') or '')) >= 2:
                recurring = True
                break
        if recurring:
            res = fr.on_recurrence(str(r.get('id') or ''), evidence='monitor detected recurrence')
        else:
            # ★ [SA V0.16.25] 只有“相关任务真实成功”才计一次 clean check；
            #   原实现每轮对每条教训无条件 mark_check，2 轮后全部 validated。
            hit = None
            _seen = set(str(x) for x in (r.get('check_evidence') or []))
            for s in oks:
                if s.get('id') and s.get('id') == str(r.get('source_id') or ''):
                    continue
                if float(s.get('ts') or 0) <= _since:
                    continue
                if ('task:' + str(s.get('id') or '')) in _seen:
                    continue
                if len(lt & fr._tokens(s.get('text') or '')) >= 2:
                    hit = s
                    break
            if hit:
                res = fr.mark_check(str(r.get('id') or ''),
                                    evidence='task:' + str(hit.get('id') or ''))
            else:
                res = {'ok': True, 'lesson': r, 'skipped': 'no_relevant_observation'}
        out.append({'id': r.get('id'), 'recurring': recurring,
                    'status': (res.get('lesson') or {}).get('status'),
                    'checks': (res.get('lesson') or {}).get('checks'),
                    'recurrence': (res.get('lesson') or {}).get('recurrence'),
                    'skill_downgraded': bool(res.get('downgraded')),
                    'skipped': res.get('skipped') or '',
                    'deduplicated': bool(res.get('deduplicated'))})
    rep = {'schema': 'dgtf.failure_lesson_monitor.v1',
           'at': time.strftime('%Y-%m-%dT%H:%M:%S'),
           'current_failures': len(fails), 'current_successes': len(oks),
           'lessons': len(rows),
           'skipped': sum(1 for x in out if x.get('skipped')),
           'results': out}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding='utf-8')
    print(json.dumps({'lessons': len(rows), 'results': out}, ensure_ascii=False, indent=1)[:3000])
    return 0


if __name__ == '__main__':
    sys.exit(main())
