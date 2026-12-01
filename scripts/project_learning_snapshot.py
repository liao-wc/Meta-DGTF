# -*- coding: utf-8 -*-
"""Unified project learning/feedback/iteration snapshot with history deltas."""
from __future__ import annotations
import json, ssl, sys, time, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOKEN = (ROOT / 'dgtf_memory' / '.access_token').read_text(encoding='utf-8').strip()
BASE = 'https://127.0.0.1:8765'
CTX = ssl._create_unverified_context()
OUT = ROOT / 'docs' / 'reports' / 'project_learning_snapshot_latest.json'
HIST = ROOT / 'dgtf_memory' / 'learning' / 'project_learning_history.jsonl'
COV = ROOT / 'docs' / 'reports' / 'project_learning_coverage_latest.json'


def get(path, timeout=45):
    sep = '&' if '?' in path else '?'
    with urllib.request.urlopen(BASE + path + sep + 't=' + TOKEN,
                                context=CTX, timeout=timeout) as r:
        return json.loads(r.read().decode('utf-8', 'replace'))


def main() -> int:
    row = {'at': time.strftime('%Y-%m-%dT%H:%M:%S'),
           'ts': time.time()}
    try:
        cov = json.loads(COV.read_text(encoding='utf-8')) if COV.is_file() else {}
        row.update({'coverage_ratio': cov.get('coverage_ratio'),
                    'coverage_passed': cov.get('passed'),
                    'coverage_total': cov.get('total'),
                    'coverage_gaps': [d.get('domain') for d in (cov.get('domains') or [])
                                      if not d.get('ok')],
                    'external_blocked': cov.get('external_blocked') or [],
                    'actionable_ratio': cov.get('actionable_ratio')})
    except Exception:  # noqa: BLE001
        pass
    try:
        kcov_p = ROOT / 'docs' / 'reports' / 'project_knowledge_coverage_latest.json'
        if kcov_p.is_file():
            _kc = json.loads(kcov_p.read_text(encoding='utf-8'))
            row.update({'knowledge_covered': _kc.get('covered'),
                        'knowledge_total': _kc.get('total'),
                        'knowledge_depth_covered': _kc.get('depth_covered'),
                        'knowledge_depth_ratio': _kc.get('depth_ratio')})
    except Exception:  # noqa: BLE001
        pass
    try:
        _sr_p = ROOT / 'docs' / 'reports' / 'skill_retrieval_stats_latest.json'
        if _sr_p.is_file():
            _sr = json.loads(_sr_p.read_text(encoding='utf-8'))
            row.update({'skill_retrieval_total': _sr.get('total'),
                        'skill_retrieval_relevant_ratio': _sr.get('relevant_ratio')})
    except Exception:  # noqa: BLE001
        pass
    try:
        st = (get('/api/self/status').get('state') or {})
        learn = st.get('learning') or {}
        feed = st.get('feedback') or {}
        cont = st.get('continuity') or {}
        row.update({'learning_runs': learn.get('runs'),
                    'learning_last': learn.get('last_run_iso'),
                    'feedback_runs': feed.get('runs'),
                    'journal_seq': cont.get('last_journal_seq'),
                    'journal_rows': cont.get('journal_rows')})
    except Exception as exc:  # noqa: BLE001
        row['self_error'] = str(exc)[:200]
    try:
        a = get('/api/sa/autonomy/status')
        row.update({'pending': a.get('pending_proposals'),
                    'policy_holds': a.get('policy_holds'),
                    'human_gates': len(a.get('human_gates') or []),
                    'external_gates': len(a.get('external_gates') or []),
                    'autopilot_cycles': (a.get('autopilot') or {}).get('guard_cycles'),
                    'self_cycle_score': (a.get('autopilot') or {}).get('last_self_cycle_score')})
    except Exception as exc:  # noqa: BLE001
        row['autonomy_error'] = str(exc)[:200]
    try:
        sk = get('/api/self/skills')
        row.update({'skills_total': sk.get('total'), 'skills_active': sk.get('active'),
                    'skills_candidate': sk.get('candidate')})
    except Exception:  # noqa: BLE001
        pass
    try:
        its = get('/api/self/iterations?limit=20').get('iterations') or []
        row['iterations_recent'] = len(its)
        row['iterations_status'] = {}
        for x in its:
            k = str(x.get('status') or 'unknown')
            row['iterations_status'][k] = row['iterations_status'].get(k, 0) + 1
    except Exception:  # noqa: BLE001
        pass
    prev = None
    try:
        if HIST.is_file():
            lines = [x for x in HIST.read_text(encoding='utf-8', errors='replace').splitlines() if x.strip()]
            if lines:
                prev = json.loads(lines[-1])
    except Exception:  # noqa: BLE001
        prev = None
    if isinstance(prev, dict):
        delta = {}
        for k in ('learning_runs', 'feedback_runs', 'journal_seq',
                  'coverage_ratio', 'pending', 'autopilot_cycles'):
            a, b = prev.get(k), row.get(k)
            if isinstance(a, (int, float)) and isinstance(b, (int, float)):
                delta[k] = round(float(b) - float(a), 3)
        row['delta'] = delta
    HIST.parent.mkdir(parents=True, exist_ok=True)
    with HIST.open('a', encoding='utf-8') as f:
        f.write(json.dumps(row, ensure_ascii=False) + chr(10))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(row, ensure_ascii=False, indent=1), encoding='utf-8')
    print(json.dumps(row, ensure_ascii=False, indent=1)[:4000])
    return 0


if __name__ == '__main__':
    sys.exit(main())